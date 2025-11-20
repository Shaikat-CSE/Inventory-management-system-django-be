"""
Test cases for Django signals
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from decimal import Decimal

from accounts.models import Tenant
from .models import Category, Brand, Unit, Product, StockMovement

User = get_user_model()


class SignalTests(TestCase):
    """Test cases for Django signals"""
    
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
            name="Electronics"
        )
        self.brand = Brand.objects.create(
            tenant=self.tenant,
            name="Samsung"
        )
        self.unit = Unit.objects.create(
            tenant=self.tenant,
            name="Piece",
            symbol="pcs",
            unit_type="count"
        )
    
    def test_stock_movement_signal_updates_product_quantity(self):
        """Test that stock movement signal updates product quantity"""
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
            created_by=self.user
        )
        
        # Create stock movement
        movement = StockMovement.objects.create(
            tenant=self.tenant,
            product=product,
            movement_type='in',
            quantity=5,
            unit_price=Decimal('80.00'),
            created_by=self.user
        )
        
        # Check if product quantity was updated
        product.refresh_from_db()
        self.assertEqual(product.quantity, 15)  # 10 + 5
    
    def test_initial_stock_movement_creation(self):
        """Test that initial stock movement is created for new products"""
        product = Product.objects.create(
            tenant=self.tenant,
            category=self.category,
            brand=self.brand,
            unit=self.unit,
            name="Test Product",
            sku="TEST002",
            price=Decimal('100.00'),
            cost_price=Decimal('80.00'),
            quantity=10,
            created_by=self.user
        )
        
        # Check if initial stock movement was created
        movements = StockMovement.objects.filter(product=product)
        self.assertEqual(movements.count(), 1)
        self.assertEqual(movements.first().movement_type, 'in')
        self.assertEqual(movements.first().quantity, 10)
        self.assertEqual(movements.first().reference_type, 'initial_stock')
