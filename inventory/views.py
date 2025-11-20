from rest_framework import viewsets, status, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum, Count, Q, F, Avg
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta, datetime
import uuid

from accounts.permissions import CanManageInventory, IsTenantStaff
from .models import (
    Category, Brand, Unit, Product, StockMovement, Transaction, 
    Supplier, PurchaseOrder, PurchaseOrderItem,
    Customer, SalesOrder, SalesOrderItem, SalesReturn, SalesReturnItem
)
from .serializers import (
    CategorySerializer, BrandSerializer, UnitSerializer,
    ProductSerializer, ProductCreateSerializer, ProductSearchSerializer,
    StockMovementSerializer, StockMovementCreateSerializer,
    TransactionSerializer, TransactionCreateSerializer,
    SupplierSerializer, PurchaseOrderSerializer, PurchaseOrderCreateSerializer,
    CustomerSerializer, SalesOrderSerializer, SalesOrderCreateSerializer,
    SalesReturnSerializer, SalesReturnCreateSerializer,
    InventoryStatsSerializer, LowStockAlertSerializer,
    BarcodeScanSerializer, BulkStockMovementSerializer
)
from .mixins import TenantMixin


class CategoryViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for category management"""
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated, CanManageInventory]


class BrandViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for brand management"""
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    permission_classes = [IsAuthenticated, CanManageInventory]


class UnitViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for unit management"""
    queryset = Unit.objects.all()
    serializer_class = UnitSerializer
    permission_classes = [IsAuthenticated, CanManageInventory]
    
    @action(detail=False, methods=['get'])
    def by_type(self, request):
        """Get units by type"""
        unit_type = request.query_params.get('type')
        if unit_type:
            queryset = self.get_queryset().filter(unit_type=unit_type)
            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data)
        return Response({'error': 'Unit type parameter required'}, status=status.HTTP_400_BAD_REQUEST)


class ProductViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for product management"""
    queryset = Product.objects.all()
    permission_classes = [IsAuthenticated, CanManageInventory]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return ProductCreateSerializer
        return ProductSerializer
    
    def get_queryset(self):
        """Override to add select_related for performance"""
        queryset = super().get_queryset()
        return queryset.select_related('category', 'brand', 'unit', 'created_by')
    
    @action(detail=False, methods=['get'])
    def low_stock(self, request):
        """Get products with low stock"""
        queryset = self.get_queryset().filter(quantity__lte=F('reorder_level'))
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def out_of_stock(self, request):
        """Get products out of stock"""
        queryset = self.get_queryset().filter(quantity=0)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_barcode(self, request):
        """Get product by barcode"""
        barcode = request.query_params.get('barcode')
        if barcode:
            try:
                product = self.get_queryset().get(barcode=barcode)
                serializer = self.get_serializer(product)
                return Response(serializer.data)
            except Product.DoesNotExist:
                return Response({'error': 'Product not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'error': 'Barcode parameter required'}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def generate_barcode(self, request, pk=None):
        """Generate new barcode for product"""
        product = self.get_object()
        old_barcode = product.barcode
        product.barcode = None  # This will trigger auto-generation
        product.save()
        
        return Response({
            'message': 'New barcode generated',
            'old_barcode': old_barcode,
            'new_barcode': product.barcode,
            'barcode_image': product.generate_barcode_image()
        })


class StockMovementViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for stock movement management"""
    queryset = StockMovement.objects.all()
    permission_classes = [IsAuthenticated, IsTenantStaff]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return StockMovementCreateSerializer
        return StockMovementSerializer
    
    def get_queryset(self):
        """Override to add select_related for performance"""
        queryset = super().get_queryset()
        return queryset.select_related('product', 'created_by')
    
    @action(detail=False, methods=['get'])
    def today(self, request):
        """Get today's stock movements"""
        today = timezone.now().date()
        queryset = self.get_queryset().filter(created_at__date=today)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def this_month(self, request):
        """Get this month's stock movements"""
        today = timezone.now().date()
        first_day = today.replace(day=1)
        queryset = self.get_queryset().filter(created_at__date__gte=first_day)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def by_product(self, request):
        """Get stock movements for a specific product"""
        product_id = request.query_params.get('product_id')
        if product_id:
            queryset = self.get_queryset().filter(product_id=product_id)
            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data)
        return Response({'error': 'Product ID parameter required'}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'])
    def bulk_movement(self, request):
        """Create multiple stock movements at once"""
        serializer = BulkStockMovementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        movements_data = serializer.validated_data['movements']
        reference_number = serializer.validated_data.get('reference_number')
        notes = serializer.validated_data.get('notes')
        
        created_movements = []
        for movement_data in movements_data:
            movement_data['tenant'] = request.user.tenant
            movement_data['created_by'] = request.user
            if reference_number:
                movement_data['reference_number'] = reference_number
            if notes:
                movement_data['notes'] = notes
            
            movement_serializer = StockMovementCreateSerializer(data=movement_data)
            movement_serializer.is_valid(raise_exception=True)
            movement = movement_serializer.save()
            created_movements.append(movement)
        
        response_serializer = StockMovementSerializer(created_movements, many=True)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class TransactionViewSet(viewsets.ModelViewSet):
    """ViewSet for transaction management (legacy)"""
    queryset = Transaction.objects.all()
    permission_classes = [IsAuthenticated, IsTenantStaff]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return TransactionCreateSerializer
        return TransactionSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.is_super_admin:
            return Transaction.objects.select_related('product', 'created_by')
        elif user.tenant:
            return Transaction.objects.filter(tenant=user.tenant).select_related('product', 'created_by')
        return Transaction.objects.none()
    
    def perform_create(self, serializer):
        serializer.save(
            tenant=self.request.user.tenant,
            created_by=self.request.user
        )
    
    @action(detail=False, methods=['get'])
    def today(self, request):
        """Get today's transactions"""
        today = timezone.now().date()
        queryset = self.get_queryset().filter(created_at__date=today)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def this_month(self, request):
        """Get this month's transactions"""
        today = timezone.now().date()
        first_day = today.replace(day=1)
        queryset = self.get_queryset().filter(created_at__date__gte=first_day)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class CustomerViewSet(TenantMixin, viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated, CanManageInventory]

class SupplierViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for supplier management"""
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated, CanManageInventory]


class SalesOrderViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for sales order management"""
    queryset = SalesOrder.objects.all()
    permission_classes = [IsAuthenticated, CanManageInventory]

    def get_serializer_class(self):
        if self.action == 'create':
            return SalesOrderCreateSerializer
        return SalesOrderSerializer

    def perform_create(self, serializer):
        order_number = f"SO-{timezone.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        tenant = self.get_tenant()
        if not tenant:
            raise ValidationError('No store selected. Please select a store and try again.')
        so = serializer.save(
            tenant=tenant,
            created_by=self.request.user,
            order_number=order_number,
            status='confirmed'
        )
        # Create stock-out movements for all items and update product qty
        for item in so.items.all():
            StockMovement.objects.create(
                tenant=so.tenant,
                product=item.product,
                movement_type='out',
                quantity=item.quantity,
                unit_price=item.unit_price,
                reference_number=so.order_number,
                reference_type='sales_order',
                reference_id=so.id,
                notes=f'Sold via SO {so.order_number}',
                created_by=self.request.user
            )
            item.product.quantity -= item.quantity
            item.product.save()


class SalesReturnViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for sales return management"""
    queryset = SalesReturn.objects.all()
    permission_classes = [IsAuthenticated, CanManageInventory]

    def get_serializer_class(self):
        if self.action == 'create':
            return SalesReturnCreateSerializer
        return SalesReturnSerializer

    def perform_create(self, serializer):
        return_number = f"SR-{timezone.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        tenant = self.get_tenant()
        if not tenant:
            raise ValidationError('No store selected. Please select a store and try again.')
        sr = serializer.save(
            tenant=tenant,
            created_by=self.request.user,
            return_number=return_number
        )
        # Create return movements and update product qty
        for item in sr.items.all():
            StockMovement.objects.create(
                tenant=sr.tenant,
                product=item.product,
                movement_type='return',
                quantity=item.quantity,
                unit_price=item.unit_price,
                reference_number=sr.return_number,
                reference_type='sales_return',
                reference_id=sr.id,
                notes=f'Returned via SR {sr.return_number}',
                created_by=self.request.user
            )
            item.product.quantity += item.quantity
            item.product.save()


class PurchaseOrderViewSet(TenantMixin, viewsets.ModelViewSet):
    """ViewSet for purchase order management"""
    queryset = PurchaseOrder.objects.all()
    permission_classes = [IsAuthenticated, CanManageInventory]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return PurchaseOrderCreateSerializer
        return PurchaseOrderSerializer
    
    def perform_create(self, serializer):
        # Generate PO number
        po_number = f"PO-{timezone.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        tenant = self.get_tenant()
        if not tenant:
            raise ValidationError('No store selected. Please select a store and try again.')
        serializer.save(
            tenant=tenant,
            created_by=self.request.user,
            po_number=po_number
        )
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve purchase order"""
        po = self.get_object()
        po.status = 'approved'
        po.save()
        return Response({'message': 'Purchase order approved successfully'})
    
    @action(detail=True, methods=['post'])
    def receive(self, request, pk=None):
        """Receive purchase order"""
        po = self.get_object()
        if po.status != 'approved':
            return Response(
                {'error': 'Purchase order must be approved before receiving'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        po.status = 'received'
        po.save()
        
        # Create stock-in movements for all items
        for item in po.items.all():
            StockMovement.objects.create(
                tenant=po.tenant,
                product=item.product,
                movement_type='in',
                quantity=item.quantity,
                unit_price=item.unit_price,
                reference_number=po.po_number,
                reference_type='purchase_order',
                reference_id=po.id,
                notes=f'Received from PO {po.po_number}',
                created_by=request.user
            )
            # Update product quantity
            item.product.quantity += item.quantity
            item.product.save()
        
        return Response({'message': 'Purchase order received successfully'})


class InventoryStatsView(TenantMixin, generics.GenericAPIView):
    """View for inventory statistics"""
    permission_classes = [IsAuthenticated, CanManageInventory]
    
    def get(self, request):
        tenant = self.get_tenant()
        if not tenant and not request.user.is_super_admin:
            return Response({'error': 'No tenant access'}, status=status.HTTP_403_FORBIDDEN)
        
        if request.user.is_super_admin and tenant:
            products = Product.objects.for_tenant(tenant)
            transactions = Transaction.objects.for_tenant(tenant)
            movements = StockMovement.objects.for_tenant(tenant)
        elif request.user.is_super_admin:
            products = Product.objects.all_tenants()
            transactions = Transaction.objects.all_tenants()
            movements = StockMovement.objects.all_tenants()
        else:
            products = Product.objects.all()  # Auto-filtered by manager
            transactions = Transaction.objects.all()
            movements = StockMovement.objects.all()
        
        today = timezone.now().date()
        first_day = today.replace(day=1)
        
        # Aggregate total inventory value using Cast to Decimal for multiplication
        from django.db.models import DecimalField
        from django.db.models.functions import Cast

        total_value_qs = products.aggregate(
            total=Sum(Cast(F('price'), output_field=DecimalField(max_digits=15, decimal_places=2)) * F('quantity'))
        )

        stats = {
            'total_products': products.count(),
            'low_stock_products': products.filter(quantity__lte=F('reorder_level')).count(),
            'out_of_stock_products': products.filter(quantity=0).count(),
            'total_value': total_value_qs.get('total') or 0,
            'total_movements_today': movements.filter(
                created_at__date=today
            ).count(),
            'total_movements_this_month': movements.filter(
                created_at__date__gte=first_day
            ).count(),
            'total_transactions_today': transactions.filter(
                created_at__date=today
            ).count(),
            'total_transactions_this_month': transactions.filter(
                created_at__date__gte=first_day
            ).count(),
        }
        
        serializer = InventoryStatsSerializer(stats)
        return Response(serializer.data)


class LowStockAlertsView(generics.GenericAPIView):
    """View for low stock alerts with urgency levels"""
    permission_classes = [IsAuthenticated, CanManageInventory]
    
    def get(self, request):
        user = request.user
        if user.is_super_admin:
            products = Product.objects.all()
            movements = StockMovement.objects.all()
        elif user.tenant:
            products = Product.objects.filter(tenant=user.tenant)
            movements = StockMovement.objects.filter(tenant=user.tenant)
        else:
            return Response({'error': 'No tenant access'}, status=status.HTTP_403_FORBIDDEN)
        
        low_stock_products = products.filter(quantity__lte=F('reorder_level'))
        alerts = []
        
        for product in low_stock_products:
            # Calculate days since last movement
            last_movement = movements.filter(product=product).order_by('-created_at').first()
            days_since_last = 0
            if last_movement:
                days_since_last = (timezone.now().date() - last_movement.created_at.date()).days
            
            # Determine urgency level
            urgency_level = 'low'
            if product.quantity == 0:
                urgency_level = 'critical'
            elif product.quantity <= product.reorder_level * 0.5:
                urgency_level = 'high'
            elif product.quantity <= product.reorder_level * 0.8:
                urgency_level = 'medium'
            
            alerts.append({
                'product_id': product.id,
                'product_name': product.name,
                'sku': product.sku,
                'current_quantity': product.quantity,
                'reorder_level': product.reorder_level,
                'days_since_last_movement': days_since_last,
                'urgency_level': urgency_level
            })
        
        # Sort by urgency (critical first)
        urgency_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        alerts.sort(key=lambda x: urgency_order.get(x['urgency_level'], 4))
        
        serializer = LowStockAlertSerializer(alerts, many=True)
        return Response(serializer.data)


class BarcodeScanView(generics.GenericAPIView):
    """View for barcode scanning operations"""
    permission_classes = [IsAuthenticated, IsTenantStaff]
    
    def post(self, request):
        serializer = BarcodeScanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        barcode = serializer.validated_data['barcode']
        action = serializer.validated_data['action']
        
        user = request.user
        if user.is_super_admin:
            products = Product.objects.all()
        elif user.tenant:
            products = Product.objects.filter(tenant=user.tenant)
        else:
            return Response({'error': 'No tenant access'}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            product = products.get(barcode=barcode)
        except Product.DoesNotExist:
            return Response({'error': 'Product not found'}, status=status.HTTP_404_NOT_FOUND)
        
        if action == 'lookup':
            product_serializer = ProductSerializer(product)
            return Response({
                'action': 'lookup',
                'product': product_serializer.data
            })
        
        # For other actions, return product info with action context
        product_serializer = ProductSerializer(product)
        return Response({
            'action': action,
            'product': product_serializer.data,
            'message': f'Product found for {action} operation'
        })


class DashboardView(generics.GenericAPIView):
    """View for dashboard data"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        if user.is_super_admin:
            products = Product.objects.all()
            transactions = Transaction.objects.all()
            categories = Category.objects.all()
        elif user.tenant:
            products = Product.objects.filter(tenant=user.tenant)
            transactions = Transaction.objects.filter(tenant=user.tenant)
            categories = Category.objects.filter(tenant=user.tenant)
        else:
            return Response({'error': 'No tenant access'}, status=status.HTTP_403_FORBIDDEN)
        
        # Recent transactions
        recent_transactions = transactions.order_by('-created_at')[:10]
        
        # Low stock products
        low_stock_products = products.filter(quantity__lte=F('reorder_level'))[:5]
        
        # Category distribution
        category_stats = categories.annotate(
            product_count=Count('products')
        ).values('name', 'product_count')
        
        # Monthly transaction trend (last 6 months)
        monthly_trend = []
        for i in range(6):
            month_start = timezone.now().replace(day=1) - timedelta(days=30*i)
            month_end = month_start.replace(day=28) + timedelta(days=4)
            month_end = month_end.replace(day=1) - timedelta(days=1)
            
            count = transactions.filter(
                created_at__date__gte=month_start,
                created_at__date__lte=month_end
            ).count()
            
            monthly_trend.append({
                'month': month_start.strftime('%B %Y'),
                'count': count
            })
        
        return Response({
            'recent_transactions': TransactionSerializer(recent_transactions, many=True).data,
            'low_stock_products': ProductSerializer(low_stock_products, many=True).data,
            'category_stats': list(category_stats),
            'monthly_trend': monthly_trend,
        })
