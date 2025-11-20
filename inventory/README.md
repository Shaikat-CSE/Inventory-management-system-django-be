# PrimeX ERP Inventory Management Module

## Overview

This module provides comprehensive inventory management functionality for the PrimeX ERP system, including product management, stock tracking, barcode support, and advanced analytics.

## Features

### Core Models

- **Category**: Product categorization with tenant isolation
- **Brand**: Product brand management with logo support
- **Unit**: Unit of measurement with type classification and conversion factors
- **Product**: Complete product management with auto-barcode generation
- **StockMovement**: Detailed stock movement tracking with validation
- **Transaction**: Legacy transaction support for backward compatibility

### Key Features

1. **Auto Barcode Generation**: Products automatically get unique barcodes
2. **Stock Movement Tracking**: Comprehensive tracking of all inventory changes
3. **Low Stock Alerts**: Intelligent alerts with urgency levels
4. **Barcode Scanning**: API support for barcode operations
5. **Bulk Operations**: Support for bulk stock movements
6. **Advanced Search**: Multi-criteria product search
7. **Analytics**: Comprehensive inventory statistics and reporting

## API Endpoints

### Categories
- `GET /api/inventory/categories/` - List categories
- `POST /api/inventory/categories/` - Create category
- `GET /api/inventory/categories/{id}/` - Get category details
- `PUT /api/inventory/categories/{id}/` - Update category
- `DELETE /api/inventory/categories/{id}/` - Delete category

### Brands
- `GET /api/inventory/brands/` - List brands
- `POST /api/inventory/brands/` - Create brand
- `GET /api/inventory/brands/{id}/` - Get brand details
- `PUT /api/inventory/brands/{id}/` - Update brand
- `DELETE /api/inventory/brands/{id}/` - Delete brand

### Units
- `GET /api/inventory/units/` - List units
- `GET /api/inventory/units/by_type/?type=count` - Get units by type
- `POST /api/inventory/units/` - Create unit
- `GET /api/inventory/units/{id}/` - Get unit details
- `PUT /api/inventory/units/{id}/` - Update unit
- `DELETE /api/inventory/units/{id}/` - Delete unit

### Products
- `GET /api/inventory/products/` - List products
- `POST /api/inventory/products/` - Create product
- `GET /api/inventory/products/{id}/` - Get product details
- `PUT /api/inventory/products/{id}/` - Update product
- `DELETE /api/inventory/products/{id}/` - Delete product
- `GET /api/inventory/products/low_stock/` - Get low stock products
- `GET /api/inventory/products/out_of_stock/` - Get out of stock products
- `GET /api/inventory/products/by_barcode/?barcode=123456` - Get product by barcode
- `POST /api/inventory/products/search/` - Advanced product search
- `POST /api/inventory/products/{id}/generate_barcode/` - Generate new barcode

### Stock Movements
- `GET /api/inventory/stock-movements/` - List stock movements
- `POST /api/inventory/stock-movements/` - Create stock movement
- `GET /api/inventory/stock-movements/{id}/` - Get stock movement details
- `GET /api/inventory/stock-movements/today/` - Get today's movements
- `GET /api/inventory/stock-movements/this_month/` - Get this month's movements
- `GET /api/inventory/stock-movements/by_product/?product_id=1` - Get movements by product
- `POST /api/inventory/stock-movements/bulk_movement/` - Bulk stock movements

### Analytics & Reports
- `GET /api/inventory/stats/` - Inventory statistics
- `GET /api/inventory/dashboard/` - Dashboard data
- `GET /api/inventory/low-stock-alerts/` - Low stock alerts with urgency
- `POST /api/inventory/barcode-scan/` - Barcode scanning operations

## Usage Examples

### Creating a Product

```python
# Create a new product
data = {
    'category': 1,
    'brand': 1,
    'unit': 1,
    'name': 'Samsung Galaxy S21',
    'sku': 'SGS21-001',
    'price': '999.99',
    'cost_price': '750.00',
    'quantity': 50,
    'reorder_level': 10,
    'max_stock_level': 100
}
response = client.post('/api/inventory/products/', data)
```

### Stock Movement

```python
# Stock in
data = {
    'product': 1,
    'movement_type': 'in',
    'quantity': 25,
    'unit_price': '750.00',
    'reference_number': 'PO-2024-001',
    'notes': 'Stock received from supplier'
}
response = client.post('/api/inventory/stock-movements/', data)
```

### Product Search

```python
# Advanced search
data = {
    'query': 'Samsung',
    'category': 1,
    'brand': 1,
    'low_stock_only': True
}
response = client.post('/api/inventory/products/search/', data)
```

### Barcode Operations

```python
# Barcode lookup
data = {
    'barcode': '123456789012',
    'action': 'lookup'
}
response = client.post('/api/inventory/barcode-scan/', data)
```

## Django Signals

The module includes automatic signal handlers:

1. **Stock Movement Signal**: Automatically updates product quantities when stock movements are created
2. **Initial Stock Signal**: Creates initial stock movement when products are created with quantity > 0
3. **Validation Signals**: Validates stock movements and product data before saving

## Testing

The module includes comprehensive tests:

- **Model Tests**: Test model creation, validation, and business logic
- **API Tests**: Test all API endpoints and responses
- **Signal Tests**: Test Django signal functionality
- **Validation Tests**: Test data validation and constraints

Run tests with:
```bash
python manage.py test inventory
```

## API Documentation

The module includes automatic API documentation:

- **Swagger UI**: Available at `/api/docs/`
- **ReDoc**: Available at `/api/redoc/`
- **OpenAPI Schema**: Available at `/api/schema/`

## Dependencies

- Django 5.2.5+
- Django REST Framework 3.16.1+
- python-barcode 0.15.1+
- Pillow 10.0.1+
- drf-spectacular 0.26.5+

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run migrations:
```bash
python manage.py makemigrations inventory
python manage.py migrate
```

3. Create superuser:
```bash
python manage.py createsuperuser
```

4. Run development server:
```bash
python manage.py runserver
```

## Security Features

- Tenant isolation for multi-tenant support
- JWT authentication required for all endpoints
- Permission-based access control
- Input validation and sanitization
- SQL injection protection through Django ORM

## Performance Optimizations

- Database indexes on frequently queried fields
- Select related queries to reduce database hits
- Pagination for large datasets
- Efficient filtering and search capabilities

## Future Enhancements

- Barcode image generation and storage
- Advanced reporting and analytics
- Integration with external barcode scanners
- Automated reorder point calculations
- Multi-location inventory support
- Batch and expiry date tracking
