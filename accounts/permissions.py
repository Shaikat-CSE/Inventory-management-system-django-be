from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied


class IsSuperAdmin(permissions.BasePermission):
    """
    Permission class to check if user is a Super Admin.
    """
    
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_super_admin


class IsTenantAdmin(permissions.BasePermission):
    """
    Permission class to check if user is a Tenant Admin.
    """
    
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and 
            request.user.is_admin and 
            request.user.tenant is not None
        )


class IsTenantManager(permissions.BasePermission):
    """
    Permission class to check if user is a Tenant Manager or Admin.
    """
    
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and 
            request.user.role in ['admin', 'manager'] and 
            request.user.tenant is not None
        )


class IsTenantStaff(permissions.BasePermission):
    """
    Permission class to check if user is Tenant Staff, Manager, or Admin.
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        # Allow super admin globally
        if getattr(request.user, 'is_super_admin', False):
            return True
        return (
            request.user.role in ['admin', 'manager', 'staff'] and 
            request.user.tenant is not None
        )


class TenantObjectPermission(permissions.BasePermission):
    """
    Permission class to ensure users can only access objects from their tenant.
    """
    
    def has_object_permission(self, request, view, obj):
        # Super admin can access all objects
        if request.user.is_super_admin:
            return True
        
        # Check if object has tenant attribute
        if hasattr(obj, 'tenant'):
            return obj.tenant == request.user.tenant
        
        # If object doesn't have tenant, check if user has tenant
        return request.user.tenant is not None


class CanManageUsers(permissions.BasePermission):
    """
    Permission class to check if user can manage other users.
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Super admin can manage all users
        if request.user.is_super_admin:
            return True
        
        # Tenant admin can manage users within their tenant
        if request.user.is_admin and request.user.tenant:
            return True
        
        return False


class CanManageInventory(permissions.BasePermission):
    """
    Permission class to check if user can manage inventory.
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Super admin can manage all inventory
        if request.user.is_super_admin:
            return True
        
        # Tenant users can manage inventory within their tenant
        if request.user.tenant and request.user.role in ['admin', 'manager', 'staff']:
            return True
        
        return False


class CanViewReports(permissions.BasePermission):
    """
    Permission class to check if user can view reports.
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Super admin can view all reports
        if request.user.is_super_admin:
            return True
        
        # Tenant admin and manager can view reports
        if request.user.tenant and request.user.role in ['admin', 'manager']:
            return True
        
        return False


class CanManageTenantSettings(permissions.BasePermission):
    """
    Permission class to check if user can manage tenant settings.
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Super admin can manage all tenant settings
        if request.user.is_super_admin:
            return True
        
        # Tenant admin can manage their own tenant settings
        if request.user.is_admin and request.user.tenant:
            return True
        
        return False


class TenantFilterBackend:
    """
    Filter backend to automatically filter querysets by tenant.
    """
    
    def filter_queryset(self, request, queryset, view):
        # Super admin can see all data
        if request.user.is_super_admin:
            return queryset
        
        # Filter by tenant for other users
        if hasattr(queryset.model, 'tenant') and request.user.tenant:
            return queryset.filter(tenant=request.user.tenant)
        
        return queryset
