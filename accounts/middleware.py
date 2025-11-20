from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from django.core.exceptions import PermissionDenied
from rest_framework import status
from rest_framework.response import Response
import threading


class TenantMiddleware(MiddlewareMixin):
    """
    Middleware to handle tenant isolation and set tenant context for requests.
    """
    
    def process_request(self, request):
        """Set tenant context for the request"""
        # Get tenant from user if authenticated
        selected_tenant = None
        header_tenant_id = request.META.get('HTTP_X_STORE_ID')

        if hasattr(request, 'user') and request.user.is_authenticated:
            if request.user.is_super_admin:
                # Super admin can select any tenant via header; otherwise None
                if header_tenant_id:
                    from accounts.models import Tenant
                    try:
                        selected_tenant = Tenant.objects.get(id=header_tenant_id, is_active=True)
                    except Tenant.DoesNotExist:
                        return JsonResponse({'error': 'Invalid X-Store-ID'}, status=400)
                request.tenant = selected_tenant
            else:
                # Regular users restricted to their own memberships (or their single tenant)
                from accounts.models import Tenant, UserStoreMembership
                user_tenant = request.user.tenant
                if header_tenant_id:
                    # Check membership
                    is_member = UserStoreMembership.objects.filter(user=request.user, tenant_id=header_tenant_id).exists()
                    # Allow legacy single-tenant if matches
                    if not is_member and user_tenant and str(user_tenant.id) == str(header_tenant_id):
                        is_member = True
                    if not is_member:
                        return JsonResponse({'error': 'Forbidden store selection'}, status=403)
                    try:
                        selected_tenant = Tenant.objects.get(id=header_tenant_id, is_active=True)
                    except Tenant.DoesNotExist:
                        return JsonResponse({'error': 'Invalid X-Store-ID'}, status=400)
                    request.tenant = selected_tenant
                else:
                    # Default to user's primary tenant
                    request.tenant = user_tenant
        else:
            request.tenant = None
        
        # Store tenant in thread local for database queries
        threading.current_thread().tenant = getattr(request, 'tenant', None)
    
    def process_response(self, request, response):
        """Clean up thread local storage"""
        if hasattr(threading.current_thread(), 'tenant'):
            delattr(threading.current_thread(), 'tenant')
        return response


class TenantFilterMiddleware(MiddlewareMixin):
    """
    Middleware to automatically filter querysets by tenant.
    """
    
    def process_request(self, request):
        """Add tenant filter to request"""
        if hasattr(request, 'user') and request.user.is_authenticated:
            if not request.user.is_super_admin and request.tenant:
                request.tenant_filter = {'tenant': request.tenant}
            else:
                request.tenant_filter = {}
        else:
            request.tenant_filter = {}


class RoleBasedAccessMiddleware(MiddlewareMixin):
    """
    Middleware to enforce role-based access control.
    """
    
    def process_request(self, request):
        """Check role-based permissions for API endpoints"""
        if not hasattr(request, 'user') or not request.user.is_authenticated:
            return None
        
        # Skip middleware for public endpoints
        public_paths = [
            '/api/auth/login/',
            '/api/auth/refresh/',
            '/api/auth/forgot-password/',
            '/api/auth/reset-password/',
        ]
        
        if request.path in public_paths:
            return None
        
        # Allow store discovery endpoints before tenant selection
        tenant_optional_paths = [
            '/api/accounts/my-stores/',
            '/api/tenants/',
        ]
        for p in tenant_optional_paths:
            if request.path.startswith(p):
                return None
        
        # Super admin has access to everything
        if request.user.is_super_admin:
            return None
        
        # Check tenant-specific permissions
        if not request.tenant:
            return JsonResponse(
                {'error': 'User not associated with any tenant'}, 
                status=403
            )
        
        # Define role-based endpoint restrictions
        endpoint_permissions = {
            # User management endpoints
            '/api/users/': ['admin'],
            '/api/users/create/': ['admin'],
            '/api/users/update/': ['admin'],
            '/api/users/delete/': ['admin'],
            
            # Inventory management endpoints
            '/api/inventory/': ['admin', 'manager', 'staff'],
            '/api/inventory/create/': ['admin', 'manager'],
            '/api/inventory/update/': ['admin', 'manager', 'staff'],
            '/api/inventory/delete/': ['admin', 'manager'],
            
            # Reports and analytics
            '/api/reports/': ['admin', 'manager'],
            '/api/analytics/': ['admin', 'manager'],
            
            # Tenant settings
            '/api/tenant/settings/': ['admin'],
        }
        
        # Check if current path requires specific permissions
        for path, allowed_roles in endpoint_permissions.items():
            if request.path.startswith(path):
                if request.user.role not in allowed_roles:
                    return JsonResponse(
                        {'error': f'Insufficient permissions. Required roles: {", ".join(allowed_roles)}'}, 
                        status=403
                    )
                break
        
        return None


class SecurityHeadersMiddleware(MiddlewareMixin):
    """
    Middleware to add security headers to responses.
    """
    
    def process_response(self, request, response):
        """Add security headers to response"""
        response['X-Content-Type-Options'] = 'nosniff'
        response['X-Frame-Options'] = 'DENY'
        response['X-XSS-Protection'] = '1; mode=block'
        response['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        response['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';"
        return response
