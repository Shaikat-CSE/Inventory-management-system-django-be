"""
Test cases for inventory API endpoints
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from decimal import Decimal

from accounts.models import Tenant
from .models import Category, Brand, Unit, Product, StockMovement

User = get_user_model()


class APITests(APITestCase):
    """Test cases for inventory API endpoints"""
    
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
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        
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
        self.product = Product.objects.create(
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
    
    def test_category_list_api(self):
        """Test category list API"""
        response = self.client.get('/api/inventory/categories/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], 'Electronics')
    
    def test_category_create_api(self):
        """Test category creation API"""
        data = {
            'name': 'Clothing',
            'description': 'Clothing products'
        }
        response = self.client.post('/api/inventory/categories/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'Clothing')
    
    def test_brand_list_api(self):
        """Test brand list API"""
        response = self.client.get('/api/inventory/brands/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], 'Samsung')
    
    def test_unit_list_api(self):
        """Test unit list API"""
        response = self.client.get('/api/inventory/units/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], 'Piece')
    
    def test_product_list_api(self):
        """Test product list API"""
        response = self.client.get('/api/inventory/products/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], 'Test Product')
    
    def test_product_create_api(self):
        """Test product creation API"""
        data = {
            'category': self.category.id,
            'brand': self.brand.id,
            'unit': self.unit.id,
            'name': 'New Product',
            'sku': 'NEW001',
            'price': '150.00',
            'cost_price': '120.00',
            'quantity': 20,
            'reorder_level': 10
        }
        response = self.client.post('/api/inventory/products/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'New Product')
        self.assertIsNotNone(response.data['barcode'])
    
    def test_product_search_api(self):
        """Test product search API"""
        data = {
            'query': 'Test',
            'low_stock_only': True
        }
        response = self.client.post('/api/inventory/products/search/', data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], 'Test Product')
    
    def test_product_by_barcode_api(self):
        """Test product lookup by barcode API"""
        response = self.client.get(f'/api/inventory/products/by_barcode/?barcode={self.product.barcode}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], 'Test Product')
    
    def test_low_stock_products_api(self):
        """Test low stock products API"""
        response = self.client.get('/api/inventory/products/low_stock/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], 'Test Product')
    
    def test_stock_movement_create_api(self):
        """Test stock movement creation API"""
        data = {
            'product': self.product.id,
            'movement_type': 'in',
            'quantity': 5,
            'unit_price': '80.00',
            'notes': 'Stock in from supplier'
        }
        response = self.client.post('/api/inventory/stock-movements/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['quantity'], 5)
        
        # Check if product quantity was updated
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 15)  # 10 + 5
    
    def test_stock_movement_insufficient_stock_api(self):
        """Test stock movement with insufficient stock"""
        data = {
            'product': self.product.id,
            'movement_type': 'out',
            'quantity': 15,  # More than available (10)
            'unit_price': '100.00',
            'notes': 'Stock out'
        }
        response = self.client.post('/api/inventory/stock-movements/', data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    
    def test_bulk_stock_movement_api(self):
        """Test bulk stock movement API"""
        data = {
            'movements': [
                {
                    'product': self.product.id,
                    'movement_type': 'in',
                    'quantity': 3,
                    'unit_price': '80.00'
                },
                {
                    'product': self.product.id,
                    'movement_type': 'in',
                    'quantity': 2,
                    'unit_price': '80.00'
                }
            ],
            'reference_number': 'BULK001',
            'notes': 'Bulk stock in'
        }
        response = self.client.post('/api/inventory/stock-movements/bulk_movement/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data), 2)
        
        # Check if product quantity was updated
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 15)  # 10 + 3 + 2
    
    def test_low_stock_alerts_api(self):
        """Test low stock alerts API"""
        response = self.client.get('/api/inventory/low-stock-alerts/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['product_name'], 'Test Product')
        self.assertEqual(response.data[0]['urgency_level'], 'low')
    
    def test_barcode_scan_api(self):
        """Test barcode scan API"""
        data = {
            'barcode': self.product.barcode,
            'action': 'lookup'
        }
        response = self.client.post('/api/inventory/barcode-scan/', data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['action'], 'lookup')
        self.assertEqual(response.data['product']['name'], 'Test Product')
    
    def test_inventory_stats_api(self):
        """Test inventory statistics API"""
        response = self.client.get('/api/inventory/stats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_products'], 1)
        self.assertEqual(response.data['low_stock_products'], 1)
        self.assertEqual(response.data['out_of_stock_products'], 0)
    
    def test_dashboard_api(self):
        """Test dashboard API"""
        response = self.client.get('/api/inventory/dashboard/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('recent_transactions', response.data)
        self.assertIn('low_stock_products', response.data)
        self.assertIn('category_stats', response.data)
        self.assertIn('monthly_trend', response.data)
