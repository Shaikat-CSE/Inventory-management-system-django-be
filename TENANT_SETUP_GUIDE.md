# Tenant Isolation Setup Guide

## Quick Start

### 1. Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 2. Run Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### 3. Create Super Admin
```bash
python manage.py createsuperuser
```

### 4. Test the Implementation

#### Create Test Tenants via Django Shell
```bash
python manage.py shell
```

```python
from accounts.models import Tenant, User
from inventory.models import Category, Product

# Create tenants
tenant1 = Tenant.objects.create(name="Store A", domain="store-a.com")
tenant2 = Tenant.objects.create(name="Store B", domain="store-b.com")

# Create users for each tenant
user1 = User.objects.create_user(
    email="admin1@storea.com",
    first_name="Admin", 
    last_name="One",
    password="testpass123",
    tenant=tenant1,
    role="admin"
)

user2 = User.objects.create_user(
    email="admin2@storeb.com",
    first_name="Admin",
    last_name="Two", 
    password="testpass123",
    tenant=tenant2,
    role="admin"
)

# Test tenant isolation
import threading

# Set tenant context for tenant1
threading.current_thread().tenant = tenant1

# Create category for tenant1
cat1 = Category.objects.create(name="Electronics", description="Electronic items")

# Switch to tenant2 context
threading.current_thread().tenant = tenant2

# Create category for tenant2 (same name, different tenant)
cat2 = Category.objects.create(name="Electronics", description="Electronic items")

# Verify isolation
print("Tenant 1 categories:", Category.objects.all().count())  # Should be 0 (current context is tenant2)

# Switch back to tenant1
threading.current_thread().tenant = tenant1
print("Tenant 1 categories:", Category.objects.all().count())  # Should be 1

# Test super admin access
threading.current_thread().tenant = None
print("All categories:", Category.objects.all_tenants().count())  # Should be 2
```

### 5. Test via API

#### Login and Get Token
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "admin1@storea.com", "password": "testpass123"}'
```

#### Create Category for Tenant 1
```bash
curl -X POST http://localhost:8000/api/inventory/categories/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "Books", "description": "Book category"}'
```

#### Login as Tenant 2 User
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "admin2@storeb.com", "password": "testpass123"}'
```

#### Try to Access Tenant 1's Categories (Should be empty)
```bash
curl -X GET http://localhost:8000/api/inventory/categories/ \
  -H "Authorization: Bearer TENANT2_TOKEN"
```

#### Create Category for Tenant 2
```bash
curl -X POST http://localhost:8000/api/inventory/categories/ \
  -H "Authorization: Bearer TENANT2_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "Books", "description": "Book category"}'
```

### 6. Test Super Admin Multi-Tenant Access

#### Login as Super Admin
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "superadmin@system.com", "password": "superpass123"}'
```

#### Access Tenant 1 Data
```bash
curl -X GET http://localhost:8000/api/inventory/categories/ \
  -H "Authorization: Bearer SUPERADMIN_TOKEN" \
  -H "X-Store-ID: 1"
```

#### Access Tenant 2 Data
```bash
curl -X GET http://localhost:8000/api/inventory/categories/ \
  -H "Authorization: Bearer SUPERADMIN_TOKEN" \
  -H "X-Store-ID: 2"
```

#### Access All Data (No X-Store-ID header)
```bash
curl -X GET http://localhost:8000/api/inventory/categories/ \
  -H "Authorization: Bearer SUPERADMIN_TOKEN"
```

## Verification Checklist

- [ ] ✅ Each tenant can only see their own data
- [ ] ✅ Same names/SKUs can exist across different tenants
- [ ] ✅ Cross-tenant access is prevented
- [ ] ✅ Super admin can access all tenant data
- [ ] ✅ Super admin can select specific tenant via header
- [ ] ✅ Foreign key relationships respect tenant boundaries
- [ ] ✅ Unique constraints work within tenant scope
- [ ] ✅ Automatic tenant assignment on create operations

## Common Issues and Solutions

### Issue: "No tenant context" errors
**Solution**: Ensure TenantMiddleware is properly configured and user has tenant assigned

### Issue: Cross-tenant foreign key errors
**Solution**: Verify that related objects belong to the same tenant

### Issue: Super admin can't access data
**Solution**: Check X-Store-ID header format and tenant ID validity

### Issue: Performance problems
**Solution**: Add database indexes on tenant fields:
```sql
CREATE INDEX idx_categories_tenant ON categories(tenant_id);
CREATE INDEX idx_products_tenant ON products(tenant_id);
-- Add for all tenant-aware tables
```

## Next Steps

1. **Frontend Integration**: Update frontend to send X-Store-ID header
2. **User Management**: Implement tenant-specific user management
3. **Reporting**: Add tenant-specific analytics and reports
4. **Backup**: Implement tenant-specific backup strategies
5. **Monitoring**: Set up tenant-specific monitoring and alerts

## Security Considerations

- Always validate tenant access in views
- Use HTTPS in production
- Implement rate limiting per tenant
- Monitor cross-tenant access attempts
- Regular security audits of tenant isolation