from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db.models import Sum, F, Count
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from datetime import datetime, timedelta

from accounts.permissions import CanViewReports
from .models import Product, Category, StockMovement, PurchaseOrder, Supplier
from .mixins import TenantMixin


class StockValuationReportView(TenantMixin, generics.GenericAPIView):
    permission_classes = [IsAuthenticated, CanViewReports]

    def get(self, request):
        tenant = self.get_tenant()
        user = request.user

        # Querysets based on tenant/super-admin selection
        if user.is_super_admin and not tenant:
            products_qs = Product.objects.all_tenants()
            categories_qs = Category.objects.all_tenants()
        elif user.is_super_admin and tenant:
            products_qs = Product.objects.for_tenant(tenant)
            categories_qs = Category.objects.for_tenant(tenant)
        else:
            products_qs = Product.objects.all()
            categories_qs = Category.objects.all()

        # Aggregations
        from django.db.models import DecimalField
        from django.db.models.functions import Cast

        valuation = products_qs.values('category_id', 'category__name').annotate(
            product_count=Count('id'),
            total_quantity=Sum('quantity'),
            total_cost=Sum(Cast(F('cost_price'), output_field=DecimalField(max_digits=15, decimal_places=2)) * F('quantity')),
            total_sale=Sum(Cast(F('price'), output_field=DecimalField(max_digits=15, decimal_places=2)) * F('quantity')),
        )

        # Compute grand totals
        grand_totals = {
            'product_count': 0,
            'total_quantity': 0,
            'total_cost': 0,
            'total_sale': 0,
            'potential_margin': 0,
        }
        results = []
        for row in valuation:
            potential_margin = (row['total_sale'] or 0) - (row['total_cost'] or 0)
            results.append({
                'category_id': row['category_id'],
                'category_name': row['category__name'],
                'product_count': row['product_count'] or 0,
                'total_quantity': row['total_quantity'] or 0,
                'total_cost': row['total_cost'] or 0,
                'total_sale': row['total_sale'] or 0,
                'potential_margin': potential_margin,
            })
            grand_totals['product_count'] += row['product_count'] or 0
            grand_totals['total_quantity'] += row['total_quantity'] or 0
            grand_totals['total_cost'] += row['total_cost'] or 0
            grand_totals['total_sale'] += row['total_sale'] or 0
            grand_totals['potential_margin'] += potential_margin

        return Response({'rows': results, 'totals': grand_totals})


class MovementsSummaryReportView(TenantMixin, generics.GenericAPIView):
    permission_classes = [IsAuthenticated, CanViewReports]

    def get(self, request):
        tenant = self.get_tenant()
        user = request.user

        # Date filters
        start_date_str = request.query_params.get('start_date')
        end_date_str = request.query_params.get('end_date')
        interval = request.query_params.get('interval', 'day')  # day or month

        try:
            start_date = datetime.fromisoformat(start_date_str).date() if start_date_str else (timezone.now().date().replace(day=1))
        except Exception:
            start_date = timezone.now().date().replace(day=1)
        try:
            end_date = datetime.fromisoformat(end_date_str).date() if end_date_str else timezone.now().date()
        except Exception:
            end_date = timezone.now().date()

        # Build base queryset
        if user.is_super_admin and not tenant:
            movements_qs = StockMovement.objects.all_tenants()
        elif user.is_super_admin and tenant:
            movements_qs = StockMovement.objects.for_tenant(tenant)
        else:
            movements_qs = StockMovement.objects.all()

        movements_qs = movements_qs.filter(created_at__date__gte=start_date, created_at__date__lte=end_date)

        # Truncate by interval
        if interval == 'month':
            truncated = TruncMonth('created_at')
        else:
            truncated = TruncDate('created_at')

        summary = movements_qs.annotate(period=truncated).values('period', 'movement_type').annotate(
            total_qty=Sum('quantity'),
            total_value=Sum(F('quantity') * F('unit_price')),
        ).order_by('period')

        # Pivot into per-period structure
        from collections import defaultdict
        periods = defaultdict(lambda: {
            'period': None,
            'in_qty': 0,
            'out_qty': 0,
            'adjustment_qty': 0,
            'return_qty': 0,
            'transfer_qty': 0,
            'damage_qty': 0,
            'expired_qty': 0,
            'value_in': 0,
            'value_out': 0,
        })

        for row in summary:
            period_key = row['period'].date() if hasattr(row['period'], 'date') else row['period']
            entry = periods[period_key]
            entry['period'] = period_key.isoformat() if hasattr(period_key, 'isoformat') else str(period_key)
            mtype = row['movement_type']
            qty = row['total_qty'] or 0
            val = row['total_value'] or 0
            if mtype == 'in':
                entry['in_qty'] += qty
                entry['value_in'] += val
            elif mtype == 'out':
                entry['out_qty'] += qty
                entry['value_out'] += val
            elif mtype == 'adjustment':
                entry['adjustment_qty'] += qty
            elif mtype == 'return':
                entry['return_qty'] += qty
            elif mtype == 'transfer':
                entry['transfer_qty'] += qty
            elif mtype == 'damage':
                entry['damage_qty'] += qty
            elif mtype == 'expired':
                entry['expired_qty'] += qty

        # Sort periods
        ordered = [periods[k] for k in sorted(periods.keys())]
        return Response({'rows': ordered})


class TopProductsReportView(TenantMixin, generics.GenericAPIView):
    permission_classes = [IsAuthenticated, CanViewReports]

    def get(self, request):
        tenant = self.get_tenant()
        user = request.user

        # Params
        start_date_str = request.query_params.get('start_date')
        end_date_str = request.query_params.get('end_date')
        direction = request.query_params.get('direction', 'out')  # 'out' or 'in'
        limit = int(request.query_params.get('limit', 10))
        category_id = request.query_params.get('category')

        try:
            start_date = datetime.fromisoformat(start_date_str).date() if start_date_str else (timezone.now().date() - timezone.timedelta(days=30))
        except Exception:
            start_date = timezone.now().date() - timezone.timedelta(days=30)
        try:
            end_date = datetime.fromisoformat(end_date_str).date() if end_date_str else timezone.now().date()
        except Exception:
            end_date = timezone.now().date()

        # Build queryset
        if user.is_super_admin and not tenant:
            movements_qs = StockMovement.objects.all_tenants()
        elif user.is_super_admin and tenant:
            movements_qs = StockMovement.objects.for_tenant(tenant)
        else:
            movements_qs = StockMovement.objects.all()

        movements_qs = movements_qs.filter(created_at__date__gte=start_date, created_at__date__lte=end_date)
        if direction in ['in', 'out']:
            movements_qs = movements_qs.filter(movement_type=direction)
        if category_id:
            movements_qs = movements_qs.filter(product__category_id=category_id)

        summary = movements_qs.values('product_id', 'product__name', 'product__sku').annotate(
            total_qty=Sum('quantity'),
            total_value=Sum(F('quantity') * F('unit_price')),
        ).order_by('-total_qty')[:limit]

        results = [{
            'product_id': row['product_id'],
            'product_name': row['product__name'],
            'sku': row['product__sku'],
            'total_qty': row['total_qty'] or 0,
            'total_value': row['total_value'] or 0,
        } for row in summary]

        return Response({'rows': results})


class SupplierSpendReportView(TenantMixin, generics.GenericAPIView):
    permission_classes = [IsAuthenticated, CanViewReports]

    def get(self, request):
        tenant = self.get_tenant()
        user = request.user

        start_date_str = request.query_params.get('start_date')
        end_date_str = request.query_params.get('end_date')
        try:
            start_date = datetime.fromisoformat(start_date_str).date() if start_date_str else (timezone.now().date().replace(day=1))
        except Exception:
            start_date = timezone.now().date().replace(day=1)
        try:
            end_date = datetime.fromisoformat(end_date_str).date() if end_date_str else timezone.now().date()
        except Exception:
            end_date = timezone.now().date()

        if user.is_super_admin and not tenant:
            po_qs = PurchaseOrder.objects.all_tenants()
        elif user.is_super_admin and tenant:
            po_qs = PurchaseOrder.objects.for_tenant(tenant)
        else:
            po_qs = PurchaseOrder.objects.all()

        po_qs = po_qs.filter(created_at__date__gte=start_date, created_at__date__lte=end_date)

        summary = po_qs.values('supplier_id', 'supplier__name').annotate(
            orders=Count('id'),
            total_amount=Sum('total_amount'),
        ).order_by('-total_amount')

        results = [{
            'supplier_id': row['supplier_id'],
            'supplier_name': row['supplier__name'],
            'orders': row['orders'] or 0,
            'total_amount': row['total_amount'] or 0,
        } for row in summary]

        totals = {
            'orders': sum(r['orders'] for r in results),
            'total_amount': sum(r['total_amount'] for r in results),
        }

        return Response({'rows': results, 'totals': totals})
