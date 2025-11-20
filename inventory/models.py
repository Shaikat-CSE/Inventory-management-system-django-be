from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.core.exceptions import ValidationError
import uuid
import barcode
from barcode.writer import ImageWriter
from io import BytesIO
import base64
from accounts.models import Tenant, User
from .managers import TenantAwareModel, TenantManager


class Category(TenantAwareModel):
    """Product category model"""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='categories')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'categories'
        unique_together = ['tenant', 'name']
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'

    def __str__(self):
        return f"{self.tenant.name} - {self.name}"


class Brand(TenantAwareModel):
    """Product brand model"""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='brands')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    logo = models.ImageField(upload_to='brands/logos/', blank=True, null=True)
    website = models.URLField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'brands'
        unique_together = ['tenant', 'name']
        verbose_name = 'Brand'
        verbose_name_plural = 'Brands'

    def __str__(self):
        return f"{self.tenant.name} - {self.name}"


class Unit(TenantAwareModel):
    """Product unit of measurement model"""
    UNIT_TYPES = [
        ('weight', 'Weight'),
        ('volume', 'Volume'),
        ('length', 'Length'),
        ('area', 'Area'),
        ('count', 'Count'),
        ('time', 'Time'),
    ]
    
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='units')
    name = models.CharField(max_length=50)
    symbol = models.CharField(max_length=10)
    unit_type = models.CharField(max_length=20, choices=UNIT_TYPES)
    conversion_factor = models.DecimalField(max_digits=10, decimal_places=4, default=1.0)
    base_unit = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='derived_units')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'units'
        unique_together = ['tenant', 'name']
        verbose_name = 'Unit'
        verbose_name_plural = 'Units'

    def __str__(self):
        return f"{self.tenant.name} - {self.name} ({self.symbol})"

    def clean(self):
        if self.base_unit and self.base_unit.unit_type != self.unit_type:
            raise ValidationError('Base unit must be of the same type')


class Product(TenantAwareModel):
    """Product model with tenant isolation and barcode support"""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    brand = models.ForeignKey(Brand, on_delete=models.SET_NULL, null=True, blank=True, related_name='products')
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='products', null=True, blank=True)
    
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=50, unique=True)
    barcode = models.CharField(max_length=50, unique=True, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    
    # Pricing
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    
    # Inventory
    quantity = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    reorder_level = models.IntegerField(default=10, validators=[MinValueValidator(0)])
    max_stock_level = models.IntegerField(default=1000, validators=[MinValueValidator(0)])
    
    # Product details
    weight = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True, validators=[MinValueValidator(0)])
    dimensions = models.CharField(max_length=100, blank=True, null=True)  # Format: "LxWxH"
    color = models.CharField(max_length=50, blank=True, null=True)
    size = models.CharField(max_length=50, blank=True, null=True)
    
    # Status and metadata
    is_active = models.BooleanField(default=True)
    is_taxable = models.BooleanField(default=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.0, validators=[MinValueValidator(0)])
    
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_products')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'products'
        unique_together = ['tenant', 'sku']
        indexes = [
            models.Index(fields=['barcode']),
            models.Index(fields=['name']),
            models.Index(fields=['category']),
            models.Index(fields=['brand']),
        ]
        verbose_name = 'Product'
        verbose_name_plural = 'Products'

    def __str__(self):
        return f"{self.tenant.name} - {self.name} ({self.sku})"

    def save(self, *args, **kwargs):
        # Auto-generate barcode if not provided
        if not self.barcode:
            self.barcode = self.generate_barcode()
        super().save(*args, **kwargs)

    def generate_barcode(self):
        """Generate a unique barcode for the product"""
        # Generate a unique 12-digit barcode
        timestamp = str(int(timezone.now().timestamp()))[-8:]  # Last 8 digits of timestamp
        random_part = str(uuid.uuid4().int)[-4:]  # Last 4 digits of UUID
        barcode_number = f"{timestamp}{random_part}"
        
        # Ensure uniqueness within tenant
        while Product.objects.filter(tenant=self.tenant, barcode=barcode_number).exists():
            random_part = str(uuid.uuid4().int)[-4:]
            barcode_number = f"{timestamp}{random_part}"
        
        return barcode_number

    def generate_barcode_image(self):
        """Generate barcode image as base64 string"""
        if not self.barcode:
            return None
        
        try:
            # Create EAN13 barcode (pad with zeros if needed)
            barcode_number = self.barcode.zfill(12)
            ean = barcode.get_barcode_class('ean13')
            ean_barcode = ean(barcode_number, writer=ImageWriter())
            
            # Generate image in memory
            buffer = BytesIO()
            ean_barcode.write(buffer)
            buffer.seek(0)
            
            # Convert to base64
            image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            return f"data:image/png;base64,{image_base64}"
        except Exception:
            return None

    @property
    def is_low_stock(self):
        return self.quantity <= self.reorder_level

    @property
    def is_out_of_stock(self):
        return self.quantity == 0

    @property
    def stock_value(self):
        return self.quantity * self.cost_price

    @property
    def margin(self):
        if self.cost_price > 0:
            return ((self.price - self.cost_price) / self.cost_price) * 100
        return 0

    def clean(self):
        if self.reorder_level > self.max_stock_level:
            raise ValidationError('Reorder level cannot be greater than max stock level')


class StockMovement(TenantAwareModel):
    """Stock movement model for tracking inventory changes"""
    MOVEMENT_TYPES = [
        ('in', 'Stock In'),
        ('out', 'Stock Out'),
        ('adjustment', 'Stock Adjustment'),
        ('return', 'Return'),
        ('transfer', 'Transfer'),
        ('damage', 'Damage'),
        ('expired', 'Expired'),
    ]

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='stock_movements')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='stock_movements')
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, blank=True)
    
    # Reference information
    reference_number = models.CharField(max_length=50, blank=True, null=True)
    reference_type = models.CharField(max_length=50, blank=True, null=True)  # e.g., 'purchase_order', 'sale', 'adjustment'
    reference_id = models.PositiveIntegerField(blank=True, null=True)
    
    # Location tracking
    from_location = models.CharField(max_length=100, blank=True, null=True)
    to_location = models.CharField(max_length=100, blank=True, null=True)
    
    # Additional details
    notes = models.TextField(blank=True, null=True)
    batch_number = models.CharField(max_length=50, blank=True, null=True)
    expiry_date = models.DateField(blank=True, null=True)
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_stock_movements')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'stock_movements'
        indexes = [
            models.Index(fields=['product', 'created_at']),
            models.Index(fields=['movement_type']),
            models.Index(fields=['reference_number']),
        ]
        verbose_name = 'Stock Movement'
        verbose_name_plural = 'Stock Movements'

    def __str__(self):
        return f"{self.tenant.name} - {self.product.name} - {self.movement_type} ({self.quantity})"

    def save(self, *args, **kwargs):
        # Calculate total amount
        self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)

    def clean(self):
        if self.movement_type in ['out', 'adjustment', 'damage', 'expired']:
            if self.product.quantity < self.quantity:
                raise ValidationError(f'Insufficient stock. Available: {self.product.quantity}, Requested: {self.quantity}')


class Transaction(TenantAwareModel):
    """Legacy transaction model - kept for backward compatibility"""
    TRANSACTION_TYPES = [
        ('in', 'Stock In'),
        ('out', 'Stock Out'),
        ('adjustment', 'Stock Adjustment'),
        ('return', 'Return'),
    ]

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='transactions')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='transactions')
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    quantity = models.IntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    reference_number = models.CharField(max_length=50, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_transactions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'transactions'
        verbose_name = 'Transaction'
        verbose_name_plural = 'Transactions'

    def __str__(self):
        return f"{self.tenant.name} - {self.product.name} - {self.transaction_type}"

    def save(self, *args, **kwargs):
        # Calculate total amount
        self.total_amount = self.quantity * self.unit_price
        
        # Create corresponding stock movement
        movement_type_map = {
            'in': 'in',
            'out': 'out',
            'adjustment': 'adjustment',
            'return': 'return'
        }
        
        # Update product quantity
        if self.transaction_type in ['in', 'return']:
            self.product.quantity += self.quantity
        elif self.transaction_type in ['out', 'adjustment']:
            self.product.quantity -= self.quantity
        
        self.product.save()
        super().save(*args, **kwargs)
        
        # Create stock movement record
        StockMovement.objects.create(
            tenant=self.tenant,
            product=self.product,
            movement_type=movement_type_map.get(self.transaction_type, 'adjustment'),
            quantity=self.quantity,
            unit_price=self.unit_price,
            reference_number=self.reference_number,
            reference_type='legacy_transaction',
            reference_id=self.id,
            notes=self.notes,
            created_by=self.created_by
        )


class Customer(TenantAwareModel):
    """Customer model"""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='customers')
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'customers'
        unique_together = ['tenant', 'name']
        verbose_name = 'Customer'
        verbose_name_plural = 'Customers'

    def __str__(self):
        return f"{self.tenant.name} - {self.name}"


class Supplier(TenantAwareModel):
    """Supplier model"""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='suppliers')
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=100, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'suppliers'
        unique_together = ['tenant', 'name']
        verbose_name = 'Supplier'
        verbose_name_plural = 'Suppliers'

    def __str__(self):
        return f"{self.tenant.name} - {self.name}"


class PurchaseOrder(TenantAwareModel):
    """Purchase order model"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('received', 'Received'),
        ('cancelled', 'Cancelled'),
    ]

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='purchase_orders')
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='purchase_orders')
    po_number = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    expected_delivery = models.DateField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_purchase_orders')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'purchase_orders'
        verbose_name = 'Purchase Order'
        verbose_name_plural = 'Purchase Orders'

    def __str__(self):
        return f"{self.tenant.name} - PO {self.po_number}"


class PurchaseOrderItem(models.Model):
    """Purchase order item model"""
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='purchase_order_items')
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'purchase_order_items'
        verbose_name = 'Purchase Order Item'
        verbose_name_plural = 'Purchase Order Items'

    def save(self, *args, **kwargs):
        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)
        
        # Update purchase order total
        self.purchase_order.total_amount = sum(
            item.total_price for item in self.purchase_order.items.all()
        )
        self.purchase_order.save()


class SalesOrder(TenantAwareModel):
    """Sales order model"""
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('returned', 'Returned'),
        ('cancelled', 'Cancelled'),
    ]

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='sales_orders')
    customer = models.ForeignKey('Customer', on_delete=models.CASCADE, related_name='sales_orders')
    order_number = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_sales_orders')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sales_orders'
        verbose_name = 'Sales Order'
        verbose_name_plural = 'Sales Orders'

    def __str__(self):
        return f"{self.tenant.name} - SO {self.order_number}"


class SalesOrderItem(models.Model):
    """Sales order item"""
    sales_order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='sales_order_items')
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'sales_order_items'
        verbose_name = 'Sales Order Item'
        verbose_name_plural = 'Sales Order Items'

    def save(self, *args, **kwargs):
        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)
        # Update sales order total
        self.sales_order.total_amount = sum(item.total_price for item in self.sales_order.items.all())
        self.sales_order.save()


class SalesReturn(TenantAwareModel):
    """Sales return model"""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='sales_returns')
    sales_order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name='returns')
    return_number = models.CharField(max_length=50, unique=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_sales_returns')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'sales_returns'
        verbose_name = 'Sales Return'
        verbose_name_plural = 'Sales Returns'

    def __str__(self):
        return f"{self.tenant.name} - SR {self.return_number}"


class SalesReturnItem(models.Model):
    """Sales return item"""
    sales_return = models.ForeignKey(SalesReturn, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='sales_return_items')
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'sales_return_items'
        verbose_name = 'Sales Return Item'
        verbose_name_plural = 'Sales Return Items'

    def save(self, *args, **kwargs):
        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)
        # Update sales return total
        self.sales_return.total_amount = sum(item.total_price for item in self.sales_return.items.all())
        self.sales_return.save()
