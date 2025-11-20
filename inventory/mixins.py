"""
Mixins for tenant-aware views and serializers
"""
from rest_framework.exceptions import ValidationError
from rest_framework import status
from rest_framework.response import Response
from accounts.models import Tenant


class TenantMixin:
    """Mixin to handle tenant context in views"""
    
    def get_tenant(self):
        """Get the current tenant from request"""
        # First check if tenant is already set by middleware
        tenant = getattr(self.request, 'tenant', None)
        if tenant:
            return tenant
            
        # Fallback to header-based tenant selection
        header_tenant_id = self.request.META.get('HTTP_X_STORE_ID')
        if header_tenant_id:
            try:
                return Tenant.objects.get(id=header_tenant_id, is_active=True)
            except Tenant.DoesNotExist:
                pass
        
        # For non-super admin users, use their assigned tenant
        if hasattr(self.request, 'user') and self.request.user.is_authenticated:
            if not self.request.user.is_super_admin:
                return self.request.user.tenant
        
        return None
    
    def get_queryset(self):
        """Get queryset filtered by tenant"""
        user = self.request.user
        
        if user.is_super_admin:
            # Super admin can see all data or filter by selected tenant
            tenant = self.get_tenant()
            if tenant:
                return self.queryset.model.objects.for_tenant(tenant)
            return self.queryset.model.objects.all_tenants()
        else:
            # Regular users see only their tenant's data
            tenant = self.get_tenant()
            if tenant:
                return self.queryset.model.objects.for_tenant(tenant)
            return self.queryset.model.objects.none()
    
    def perform_create(self, serializer):
        """Ensure tenant is set when creating objects"""
        tenant = self.get_tenant()
        if not tenant:
            raise ValidationError('No store selected. Please select a store and try again.')
        
        # Set additional fields if they exist
        save_kwargs = {'tenant': tenant}
        
        # Set created_by if the model has this field
        if hasattr(serializer.Meta.model, 'created_by'):
            save_kwargs['created_by'] = self.request.user
            
        serializer.save(**save_kwargs)
    
    def perform_update(self, serializer):
        """Ensure tenant isolation during updates"""
        tenant = self.get_tenant()
        instance = serializer.instance
        
        # Verify user can update this object
        if hasattr(instance, 'tenant') and instance.tenant != tenant:
            raise ValidationError('Cannot update object from different tenant')
        
        serializer.save()
    
    def perform_destroy(self, instance):
        """Ensure tenant isolation during deletion"""
        tenant = self.get_tenant()
        
        # Verify user can delete this object
        if hasattr(instance, 'tenant') and instance.tenant != tenant:
            raise ValidationError('Cannot delete object from different tenant')
        
        instance.delete()


class TenantValidationMixin:
    """Mixin for serializers to validate tenant-specific constraints"""
    
    def validate_tenant_unique_field(self, field_name, value, exclude_current=True):
        """Validate that a field is unique within the tenant"""
        request = self.context.get('request')
        if not request or not hasattr(request, 'user'):
            return value
            
        tenant = getattr(request, 'tenant', None) or request.user.tenant
        if not tenant:
            return value
        
        # Build filter
        filter_kwargs = {field_name: value, 'tenant': tenant}
        queryset = self.Meta.model.objects.filter(**filter_kwargs)
        
        # Exclude current instance if updating
        if exclude_current and self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        
        if queryset.exists():
            raise ValidationError(f'{field_name.title()} already exists for this tenant')
        
        return value
    
    def validate_tenant_foreign_key(self, field_name, value):
        """Validate that a foreign key belongs to the same tenant"""
        if not value:
            return value
            
        request = self.context.get('request')
        if not request or not hasattr(request, 'user'):
            return value
            
        tenant = getattr(request, 'tenant', None) or request.user.tenant
        if not tenant:
            return value
        
        # Check if the related object belongs to the same tenant
        if hasattr(value, 'tenant') and value.tenant != tenant:
            raise ValidationError(f'{field_name.title()} must belong to the same store')
        
        return value