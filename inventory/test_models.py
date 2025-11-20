"""
Test cases for inventory models
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from decimal import Decimal

from accounts.models import Tenant
from .models import Category, Brand, Unit, Product, StockMovement

User = get_user_model()


class ModelTests(TestCase):
    """Test cases for inventory models"""
    
    def setUp(self):
        """Set up test data"""
        self.tenant = Tenant.objects.create(
            name="Test Tenant",
            domain="test.com"
        )
        self.user = User.objects.create_user(
            email="test@test.com",
            password="testpass123",
            tenant=self.tenant,
            first_name="Test",
            last_name="User"
        )
        self.category = Category.objects.create(
            tenant=self.tenant,
            name="Electronics",
            description="Electronic products"
        )
        self.brand = Brand.objects.create(
            tenant=self.tenant,
            name="Samsung",
            description="Samsung products"
        )
        self.unit = Unit.objects.create(
            tenant=self.tenant,
            name="Piece",
            symbol="pcs",
            unit_type="count"
        )
    
    def test_category_creation(self):
        """Test category model creation"""
        self.assertEqual(self.category.name, "Electronics")
        self.assertEqual(self.category.tenant, self.tenant)
        self.assertTrue(self.category.is_active)
    
    def test_brand_creation(self):
        """Test brand model creation"""
        self.assertEqual(self.brand.name, "Samsung")
        self.assertEqual(self.brand.tenant, self.tenant)
        self.assertTrue(self.brand.is_active)
    
    def test_unit_creation(self):
        """Test unit model creation"""
        self.assertEqual(self.unit.name, "Piece")
        self.assertEqual(self.unit.symbol, "pcs")
        self.assertEqual(self.unit.unit_type, "count")
    
    def test_product_creation_with_auto_barcode(self):
        """Test product creation with auto-generated barcode"""
        product = Product.objects.create(
            tenant=self.tenant,
            category=self.category,
            brand=self.brand,
            unit=self.unit,
            name="Test Product",
            sku="TEST001",
            price=Decimal('100.00'),
            cost_price=Decimal('80.00'),
            quantity=10,
            reorder_level=5,
            created_by=self.user
        )
        
        self.assertEqual(product.name, "Test Product")
        self.assertEqual(product.sku, "TEST001")
        self.assertIsNotNone(product.barcode)
        self.assertEqual(product.quantity, 10)
        self.assertTrue(product.is_low_stock)
        self.assertFalse(product.is_out_of_stock)
    
    def test_product_low_stock_property(self):
        """Test product low stock property"""
        product = Product.objects.create(
            tenant=self.tenant,
            category=self.category,
            brand=self.brand,
            unit=self.unit,
            name="Test Product",
            sku="TEST002",
            price=Decimal('100.00'),
            cost_price=Decimal('80.00'),
            quantity=3,
            reorder_level=5,
            created_by=self.user
        )
        
        self.assertTrue(product.is_low_stock)
        self.assertFalse(product.is_out_of_stock)
        self.assertEqual(product.stock_value, Decimal('240.00'))
        self.assertEqual(product.margin, 25.0)
    
    def test_stock_movement_creation(self):
        """Test stock movement creation"""
        product = Product.objects.create(
            tenant=self.tenant,
            category=self.category,
            brand=self.brand,
            unit=self.unit,
            name="Test Product",
            sku="TEST003",
            price=Decimal('100.00'),
            cost_price=Decimal('80.00'),
            quantity=10,
            created_by=self.user
        )
        
        movement = StockMovement.objects.create(
            tenant=self.tenant,
            product=product,
            movement_type='in',
            quantity=5,
            unit_price=Decimal('80.00'),
            created_by=self.user
        )
        
        self.assertEqual(movement.quantity, 5)
        self.assertEqual(movement.total_amount, Decimal('400.00'))
        self.assertEqual(movement.movement_type, 'in')
    
    def test_stock_movement_validation(self):
        """Test stock movement validation for insufficient stock"""
        product = Product.objects.create(
            tenant=self.tenant,
            category=self.category,
            brand=self.brand,
            unit=self.unit,
            name="Test Product",
            sku="TEST004",
            price=Decimal('100.00'),
            cost_price=Decimal('80.00'),
            quantity=5,
            created_by=self.user
        )
        
        with self.assertRaises(ValidationError):
            movement = StockMovement(
                tenant=self.tenant,
                product=product,
                movement_type='out',
                quantity=10,  # More than available
                unit_price=Decimal('80.00'),
                created_by=self.user
            )
            movement.full_clean()
    
    def test_product_validation(self):
        """Test product validation"""
        with self.assertRaises(ValidationError):
            product = Product(
                tenant=self.tenant,
                category=self.category,
                brand=self.brand,
                unit=self.unit,
                name="Test Product",
                sku="TEST005",
                price=Decimal('100.00'),
                cost_price=Decimal('80.00'),
                quantity=10,
                reorder_level=15,  # Higher than max_stock_level (default 1000)
                max_stock_level=10,  # Lower than reorder_level
                created_by=self.user
            )
            product.full_clean()
