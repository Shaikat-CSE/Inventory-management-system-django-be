from rest_framework import serializers
from django.core.exceptions import ValidationError
from .models import (
    Category, Brand, Unit, Product, StockMovement, Transaction, 
    Supplier, PurchaseOrder, PurchaseOrderItem,
    Customer, SalesOrder, SalesOrderItem, SalesReturn, SalesReturnItem
)
from .mixins import TenantValidationMixin


class CategorySerializer(TenantValidationMixin, serializers.ModelSerializer):
    """Serializer for Category model"""
    product_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Category
        fields = [
            'id', 'name', 'description', 'is_active', 'product_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'product_count', 'created_at', 'updated_at']
    
    def validate_name(self, value):
        return self.validate_tenant_unique_field('name', value)
    
    def get_product_count(self, obj):
        return obj.products.filter(is_active=True).count()


class BrandSerializer(TenantValidationMixin, serializers.ModelSerializer):
    def validate_website(self, value):
        """Allow plain domain or http(s) URL; coerce to https:// if missing scheme."""
        if not value:
            return value
        value = value.strip()
        if not value:
            return ''
        if value.startswith('http://') or value.startswith('https://'):
            return value
        return f'https://{value}'

    """Serializer for Brand model"""
    product_count = serializers.SerializerMethodField()
    # Accept website without scheme and coerce to https:// if missing
    website = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    
    class Meta:
        model = Brand
        fields = [
            'id', 'name', 'description', 'logo', 'website', 'is_active',
            'product_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'product_count', 'created_at', 'updated_at']
    
    def validate_name(self, value):
        return self.validate_tenant_unique_field('name', value)
    
    def get_product_count(self, obj):
        return obj.products.filter(is_active=True).count()


class UnitSerializer(serializers.ModelSerializer):
    """Serializer for Unit model"""
    product_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Unit
        fields = [
            'id', 'name', 'symbol', 'unit_type', 'conversion_factor',
            'base_unit', 'is_active', 'product_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'product_count', 'created_at', 'updated_at']
    
    def get_product_count(self, obj):
        return obj.products.filter(is_active=True).count()


class ProductSerializer(serializers.ModelSerializer):
    """Serializer for Product model"""
    category_name = serializers.CharField(source='category.name', read_only=True)
    brand_name = serializers.CharField(source='brand.name', read_only=True)
    unit_name = serializers.CharField(source='unit.name', read_only=True)
    unit_symbol = serializers.CharField(source='unit.symbol', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    barcode_image = serializers.SerializerMethodField()
    
    class Meta:
        model = Product
        fields = [
            'id', 'category', 'category_name', 'brand', 'brand_name', 'unit', 'unit_name', 'unit_symbol',
            'name', 'sku', 'barcode', 'barcode_image', 'description', 'price', 'cost_price',
            'quantity', 'reorder_level', 'max_stock_level', 'weight', 'dimensions', 'color', 'size',
            'is_active', 'is_taxable', 'tax_rate', 'is_low_stock', 'is_out_of_stock',
            'stock_value', 'margin', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'barcode', 'barcode_image', 'is_low_stock', 'is_out_of_stock',
            'stock_value', 'margin', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
    
    def get_barcode_image(self, obj):
        return obj.generate_barcode_image()


class ProductCreateSerializer(TenantValidationMixin, serializers.ModelSerializer):
    """Serializer for creating products"""
    
    class Meta:
        model = Product
        fields = [
            'category', 'brand', 'unit', 'name', 'sku', 'barcode', 'description',
            'price', 'cost_price', 'quantity', 'reorder_level', 'max_stock_level',
            'weight', 'dimensions', 'color', 'size', 'is_active', 'is_taxable', 'tax_rate'
        ]
    
    def validate_sku(self, value):
        return self.validate_tenant_unique_field('sku', value)
    
    def validate_barcode(self, value):
        if value:
            return self.validate_tenant_unique_field('barcode', value)
        return value
    
    def validate_category(self, value):
        return self.validate_tenant_foreign_key('category', value)
    
    def validate_brand(self, value):
        if value:
            return self.validate_tenant_foreign_key('brand', value)
        return value
    
    def validate_unit(self, value):
        if value:
            return self.validate_tenant_foreign_key('unit', value)
        return value
    
    def validate(self, attrs):
        if attrs.get('reorder_level', 0) > attrs.get('max_stock_level', 1000):
            raise serializers.ValidationError('Reorder level cannot be greater than max stock level')
        return attrs


class ProductSearchSerializer(serializers.Serializer):
    """Serializer for product search"""
    query = serializers.CharField(max_length=100, required=False)
    category = serializers.IntegerField(required=False)
    brand = serializers.IntegerField(required=False)
    barcode = serializers.CharField(max_length=50, required=False)
    low_stock_only = serializers.BooleanField(default=False)
    out_of_stock_only = serializers.BooleanField(default=False)
    is_active = serializers.BooleanField(default=True)


class StockMovementSerializer(serializers.ModelSerializer):
    """Serializer for StockMovement model"""
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_sku = serializers.CharField(source='product.sku', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = StockMovement
        fields = [
            'id', 'product', 'product_name', 'product_sku', 'movement_type', 'quantity',
            'unit_price', 'total_amount', 'reference_number', 'reference_type', 'reference_id',
            'from_location', 'to_location', 'notes', 'batch_number', 'expiry_date',
            'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'total_amount', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]


class StockMovementCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating stock movements"""
    
    class Meta:
        model = StockMovement
        fields = [
            'product', 'movement_type', 'quantity', 'unit_price', 'reference_number',
            'reference_type', 'reference_id', 'from_location', 'to_location', 'notes',
            'batch_number', 'expiry_date'
        ]
    
    def validate(self, attrs):
        product = attrs.get('product')
        movement_type = attrs.get('movement_type')
        quantity = attrs.get('quantity')
        
        if movement_type in ['out', 'adjustment', 'damage', 'expired']:
            if product.quantity < quantity:
                raise serializers.ValidationError(
                    f'Insufficient stock. Available: {product.quantity}, Requested: {quantity}'
                )
        
        return attrs


class TransactionSerializer(serializers.ModelSerializer):
    """Serializer for Transaction model (legacy)"""
    product_name = serializers.CharField(source='product.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = Transaction
        fields = [
            'id', 'product', 'product_name', 'transaction_type', 'quantity',
            'unit_price', 'total_amount', 'reference_number', 'notes',
            'created_by', 'created_by_name', 'created_at'
        ]
        read_only_fields = ['id', 'total_amount', 'created_by', 'created_by_name', 'created_at']


class TransactionCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating transactions (legacy)"""
    
    class Meta:
        model = Transaction
        fields = [
            'product', 'transaction_type', 'quantity', 'unit_price',
            'reference_number', 'notes'
        ]
    
    def validate(self, attrs):
        product = attrs.get('product')
        transaction_type = attrs.get('transaction_type')
        quantity = attrs.get('quantity')
        
        if transaction_type in ['out', 'adjustment'] and product.quantity < quantity:
            raise serializers.ValidationError('Insufficient stock for this transaction')
        
        return attrs


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ['id', 'name', 'email', 'phone', 'address', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class SupplierSerializer(serializers.ModelSerializer):
    """Serializer for Supplier model"""
    
    class Meta:
        model = Supplier
        fields = [
            'id', 'name', 'contact_person', 'email', 'phone', 'address',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    """Serializer for PurchaseOrderItem model"""
    product_name = serializers.CharField(source='product.name', read_only=True)
    
    class Meta:
        model = PurchaseOrderItem
        fields = ['id', 'product', 'product_name', 'quantity', 'unit_price', 'total_price']
        read_only_fields = ['id', 'total_price']


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """Serializer for PurchaseOrder model"""
    supplier_name = serializers.CharField(source='supplier.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    items = PurchaseOrderItemSerializer(many=True, read_only=True)
    
    class Meta:
        model = PurchaseOrder
        fields = [
            'id', 'supplier', 'supplier_name', 'po_number', 'status',
            'total_amount', 'expected_delivery', 'notes', 'created_by',
            'created_by_name', 'created_at', 'updated_at', 'items'
        ]
        read_only_fields = ['id', 'po_number', 'total_amount', 'created_by', 'created_by_name', 'created_at', 'updated_at']


class PurchaseOrderCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating purchase orders"""
    items = PurchaseOrderItemSerializer(many=True)
    
    class Meta:
        model = PurchaseOrder
        fields = ['supplier', 'expected_delivery', 'notes', 'items']
    
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        purchase_order = PurchaseOrder.objects.create(**validated_data)
        
        for item_data in items_data:
            PurchaseOrderItem.objects.create(purchase_order=purchase_order, **item_data)
        
        return purchase_order


class SalesOrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    class Meta:
        model = SalesOrderItem
        fields = ['id', 'product', 'product_name', 'quantity', 'unit_price', 'total_price']
        read_only_fields = ['id', 'total_price']


class SalesOrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    items = SalesOrderItemSerializer(many=True, read_only=True)
    class Meta:
        model = SalesOrder
        fields = ['id', 'customer', 'customer_name', 'order_number', 'status', 'total_amount', 'notes', 'created_by', 'created_by_name', 'created_at', 'updated_at', 'items']
        read_only_fields = ['id', 'order_number', 'status', 'total_amount', 'created_by', 'created_by_name', 'created_at', 'updated_at']


class SalesOrderCreateItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesOrderItem
        fields = ['product', 'quantity', 'unit_price']


class SalesOrderCreateSerializer(serializers.ModelSerializer):
    items = SalesOrderCreateItemSerializer(many=True)
    class Meta:
        model = SalesOrder
        fields = ['customer', 'notes', 'items']
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        so = SalesOrder.objects.create(**validated_data)
        for item in items_data:
            SalesOrderItem.objects.create(sales_order=so, **item)
        return so


class SalesReturnItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    class Meta:
        model = SalesReturnItem
        fields = ['id', 'product', 'product_name', 'quantity', 'unit_price', 'total_price']
        read_only_fields = ['id', 'total_price']


class SalesReturnSerializer(serializers.ModelSerializer):
    sales_order_number = serializers.CharField(source='sales_order.order_number', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    items = SalesReturnItemSerializer(many=True, read_only=True)
    class Meta:
        model = SalesReturn
        fields = ['id', 'sales_order', 'sales_order_number', 'return_number', 'total_amount', 'notes', 'created_by', 'created_by_name', 'created_at', 'updated_at', 'items']
        read_only_fields = ['id', 'return_number', 'total_amount', 'created_by', 'created_by_name', 'created_at', 'updated_at']


class SalesReturnCreateItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesReturnItem
        fields = ['product', 'quantity', 'unit_price']


class SalesReturnCreateSerializer(serializers.ModelSerializer):
    items = SalesReturnCreateItemSerializer(many=True)
    class Meta:
        model = SalesReturn
        fields = ['sales_order', 'notes', 'items']
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        sr = SalesReturn.objects.create(**validated_data)
        for item in items_data:
            SalesReturnItem.objects.create(sales_return=sr, **item)
        return sr


class InventoryStatsSerializer(serializers.Serializer):
    """Serializer for inventory statistics"""
    total_products = serializers.IntegerField()
    low_stock_products = serializers.IntegerField()
    out_of_stock_products = serializers.IntegerField()
    total_value = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_movements_today = serializers.IntegerField()
    total_movements_this_month = serializers.IntegerField()
    total_transactions_today = serializers.IntegerField()
    total_transactions_this_month = serializers.IntegerField()


class LowStockAlertSerializer(serializers.Serializer):
    """Serializer for low stock alerts"""
    product_id = serializers.IntegerField()
    product_name = serializers.CharField()
    sku = serializers.CharField()
    current_quantity = serializers.IntegerField()
    reorder_level = serializers.IntegerField()
    days_since_last_movement = serializers.IntegerField()
    urgency_level = serializers.CharField()  # 'low', 'medium', 'high', 'critical'


class BarcodeScanSerializer(serializers.Serializer):
    """Serializer for barcode scanning"""
    barcode = serializers.CharField(max_length=50)
    action = serializers.ChoiceField(choices=['lookup', 'stock_in', 'stock_out', 'adjustment'])


class BulkStockMovementSerializer(serializers.Serializer):
    """Serializer for bulk stock movements"""
    movements = StockMovementCreateSerializer(many=True)
    reference_number = serializers.CharField(max_length=50, required=False)
    notes = serializers.CharField(required=False)
