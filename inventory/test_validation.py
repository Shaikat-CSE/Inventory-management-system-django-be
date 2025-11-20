"""
Test cases for validation logic
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from accounts.models import Tenant
from .models import Category, Brand, Unit, Product
from decimal import Decimal

User = get_user_model()


class ValidationTests(TestCase):
    """Test cases for validation logic"""
    
    def setUp(self):
        """Set up test data"""
        self.tenant = Tenant.objects.create(
            name="Test Tenant",
            domain="test.com"
        )
        self.user = User.objects.create_user(
            email="test@test.com",
            password="testpass123",
            tenant=self.tenant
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
    
    def test_duplicate_sku_validation(self):
        """Test duplicate SKU validation"""
        Product.objects.create(
            tenant=self.tenant,
            category=self.category,
            brand=self.brand,
            unit=self.unit,
            name="Test Product 1",
            sku="TEST001",
            price=Decimal('100.00'),
            cost_price=Decimal('80.00'),
            created_by=self.user
        )
        
        with self.assertRaises(ValidationError):
            product = Product(
                tenant=self.tenant,
                category=self.category,
                brand=self.brand,
                unit=self.unit,
                name="Test Product 2",
                sku="TEST001",  # Duplicate SKU
                price=Decimal('100.00'),
                cost_price=Decimal('80.00'),
                created_by=self.user
            )
            product.full_clean()
    
    def test_duplicate_barcode_validation(self):
        """Test duplicate barcode validation"""
        product1 = Product.objects.create(
            tenant=self.tenant,
            category=self.category,
            brand=self.brand,
            unit=self.unit,
            name="Test Product 1",
            sku="TEST001",
            barcode="123456789012",
            price=Decimal('100.00'),
            cost_price=Decimal('80.00'),
            created_by=self.user
        )
        
        with self.assertRaises(ValidationError):
            product2 = Product(
                tenant=self.tenant,
                category=self.category,
                brand=self.brand,
                unit=self.unit,
                name="Test Product 2",
                sku="TEST002",
                barcode="123456789012",  # Duplicate barcode
                price=Decimal('100.00'),
                cost_price=Decimal('80.00'),
                created_by=self.user
            )
            product2.full_clean()
    
    def test_unit_type_validation(self):
        """Test unit type validation"""
        base_unit = Unit.objects.create(
            tenant=self.tenant,
            name="Kilogram",
            symbol="kg",
            unit_type="weight"
        )
        
        with self.assertRaises(ValidationError):
            unit = Unit(
                tenant=self.tenant,
                name="Meter",
                symbol="m",
                unit_type="length",
                base_unit=base_unit  # Different unit type
            )
            unit.full_clean()
