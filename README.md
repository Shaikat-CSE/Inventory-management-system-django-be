# PrimeX ERP Inventory Management System - Backend

A comprehensive Django REST Framework backend for a multi-tenant inventory management system with JWT authentication, barcode generation, and advanced inventory tracking capabilities.

## 🚀 Features

- **Multi-Tenant Architecture**: Support for multiple stores with tenant isolation
- **JWT Authentication**: Secure token-based authentication with refresh tokens
- **Inventory Management**: Complete product, category, brand, and unit management
- **Barcode Generation**: Automatic barcode generation for products
- **Stock Tracking**: Real-time stock movement tracking and analytics
- **Purchase Orders**: Complete purchase order management system
- **Supplier Management**: Comprehensive supplier database
- **Analytics & Reporting**: Inventory analytics and reporting endpoints
- **API Documentation**: Auto-generated OpenAPI/Swagger documentation
- **CORS Support**: Cross-origin resource sharing for frontend integration

## 🛠️ Technology Stack

- **Django 5.2.5**: Web framework
- **Django REST Framework 3.16.1**: API framework
- **JWT Authentication**: Token-based authentication
- **SQLite**: Database (configurable for production)
- **Python 3.12+**: Programming language
- **Django CORS Headers**: CORS support
- **DRF Spectacular**: API documentation
- **Python Decouple**: Environment variable management

## 📋 Prerequisites

- Python 3.12 or higher
- pip (Python package installer)
- Git

## 🔧 Installation

### 1. Clone the Repository
```bash
git clone <repository-url>
cd backend
```

### 2. Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Environment Configuration
```bash
# Copy the example environment file
cp .env.example .env

# Edit the .env file with your configuration
nano .env
```

### 5. Database Setup
```bash
# Run migrations
python manage.py migrate

# Create superuser (optional)
python manage.py createsuperuser
```

### 6. Run Development Server
```bash
python manage.py runserver
```

The API will be available at `http://localhost:8000/api/`

## ⚙️ Environment Variables

Create a `.env` file in the backend directory with the following variables:

```env
# Django Settings
SECRET_KEY=your_secret_key_here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DATABASE_ENGINE=django.db.backends.sqlite3
DATABASE_NAME=db.sqlite3

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173

# Frontend URL
FRONTEND_URL=http://localhost:3000

# JWT Settings
JWT_ACCESS_TOKEN_LIFETIME=3600
JWT_REFRESH_TOKEN_LIFETIME=86400

# Email Settings
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=noreply@inventory.com

# Security Settings
SECURE_SSL_REDIRECT=False
SESSION_COOKIE_SECURE=False
CSRF_COOKIE_SECURE=False
```

## 📚 API Documentation

### Authentication Endpoints
- `POST /api/auth/login/` - User login
- `POST /api/auth/refresh/` - Refresh JWT token
- `POST /api/auth/logout/` - User logout
- `POST /api/auth/register/` - User registration
- `POST /api/auth/password-reset/` - Password reset request
- `POST /api/auth/password-reset-confirm/` - Password reset confirmation

### Store Management
- `GET /api/tenants/` - List all stores (admin only)
- `GET /api/tenants/my-stores/` - Get user's assigned stores
- `POST /api/tenants/` - Create new store (admin only)
- `GET /api/tenants/{id}/` - Get store details
- `PUT /api/tenants/{id}/` - Update store
- `DELETE /api/tenants/{id}/` - Delete store

### Inventory Management
- `GET /api/inventory/products/` - List products
- `POST /api/inventory/products/` - Create product
- `GET /api/inventory/products/{id}/` - Get product details
- `PUT /api/inventory/products/{id}/` - Update product
- `DELETE /api/inventory/products/{id}/` - Delete product

- `GET /api/inventory/categories/` - List categories
- `POST /api/inventory/categories/` - Create category
- `GET /api/inventory/brands/` - List brands
- `POST /api/inventory/brands/` - Create brand
- `GET /api/inventory/units/` - List units
- `POST /api/inventory/units/` - Create unit

### Stock Management
- `GET /api/inventory/stock-movements/` - List stock movements
- `POST /api/inventory/stock-movements/` - Create stock movement
- `GET /api/inventory/transactions/` - List transactions
- `POST /api/inventory/transactions/` - Create transaction

### Analytics
- `GET /api/inventory/analytics/low-stock/` - Low stock alerts
- `GET /api/inventory/analytics/stock-value/` - Stock value analytics
- `GET /api/inventory/analytics/movement-summary/` - Movement summary

### Barcode Operations
- `GET /api/inventory/barcode/{barcode}/` - Get product by barcode
- `POST /api/inventory/barcode/scan/` - Scan barcode

## 🔐 Authentication

The API uses JWT (JSON Web Token) authentication. Include the token in the Authorization header:

```bash
Authorization: Bearer <your_jwt_token>
```

### Store Selection
For multi-tenant operations, include the store ID in the X-Store-ID header:

```bash
X-Store-ID: <store_id>
```

## 🏗️ Project Structure

```
backend/
├── inventory_system/          # Django project settings
│   ├── __init__.py
│   ├── settings.py           # Main settings file
│   ├── urls.py               # URL configuration
│   └── wsgi.py
├── accounts/                  # User and tenant management
│   ├── models.py             # User, Tenant, UserStoreMembership models
│   ├── views.py              # Authentication and tenant views
│   ├── serializers.py        # User and tenant serializers
│   ├── admin.py              # Django admin configuration
│   └── middleware.py         # Tenant middleware
├── inventory/                 # Inventory management
│   ├── models.py             # Product, Category, Brand, Unit models
│   ├── views.py              # Inventory views and ViewSets
│   ├── serializers.py        # Inventory serializers
│   └── admin.py              # Inventory admin configuration
├── requirements.txt           # Python dependencies
├── .env.example              # Environment variables template
├── .env                      # Environment variables (not in git)
└── manage.py                 # Django management script
```

## 🚀 Deployment

### Production Settings
1. Set `DEBUG=False` in your `.env` file
2. Configure a production database (PostgreSQL recommended)
3. Set up proper email configuration
4. Configure static file serving
5. Set up SSL/HTTPS
6. Update `ALLOWED_HOSTS` with your domain

### Docker Deployment (Optional)
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
```

## 🧪 Testing

```bash
# Run tests
python manage.py test

# Run specific app tests
python manage.py test accounts
python manage.py test inventory
```

## 📝 API Documentation

Interactive API documentation is available at:
- Swagger UI: `http://localhost:8000/api/schema/swagger-ui/`
- ReDoc: `http://localhost:8000/api/schema/redoc/`

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License.

## 🆘 Support

For support and questions, please contact the development team or create an issue in the repository.

## 🔄 Changelog

### Version 1.0.0
- Initial release
- Multi-tenant architecture
- JWT authentication
- Complete inventory management
- Barcode generation
- Stock tracking
- Analytics and reporting
- API documentation
