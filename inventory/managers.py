"""
Custom managers and querysets for tenant isolation
"""
import threading
from django.db import models
from django.core.exceptions import ValidationError


class TenantQuerySet(models.QuerySet):
    """QuerySet that automatically filters by tenant"""
    
    def filter_by_tenant(self, tenant=None):
        """Filter queryset by tenant"""
        if tenant is None:
            tenant = getattr(threading.current_thread(), 'tenant', None)
        
        if tenant:
            return self.filter(tenant=tenant)
        return self.none()


class TenantManager(models.Manager):
    """Manager that automatically filters by tenant"""
    
    def get_queryset(self):
        """Return queryset filtered by current tenant"""
        tenant = getattr(threading.current_thread(), 'tenant', None)
        if tenant:
            return TenantQuerySet(self.model, using=self._db).filter(tenant=tenant)
        return TenantQuerySet(self.model, using=self._db)
    
    def all_tenants(self):
        """Return all objects across all tenants (for super admin use)"""
        return TenantQuerySet(self.model, using=self._db)
    
    def for_tenant(self, tenant):
        """Return objects for a specific tenant"""
        return TenantQuerySet(self.model, using=self._db).filter(tenant=tenant)


class TenantAwareModel(models.Model):
    """Abstract base model that provides tenant isolation"""
    
    objects = TenantManager()
    all_objects = models.Manager()  # Bypass tenant filtering
    
    class Meta:
        abstract = True
    
    def save(self, *args, **kwargs):
        """Ensure tenant is set before saving"""
        if not hasattr(self, 'tenant') or not self.tenant:
            tenant = getattr(threading.current_thread(), 'tenant', None)
            if tenant:
                self.tenant = tenant
            else:
                raise ValidationError('Tenant must be specified for this operation')
        super().save(*args, **kwargs)
    
    def delete(self, *args, **kwargs):
        """Ensure only objects from current tenant can be deleted"""
        current_tenant = getattr(threading.current_thread(), 'tenant', None)
        if current_tenant and hasattr(self, 'tenant') and self.tenant != current_tenant:
            raise ValidationError('Cannot delete object from different tenant')
        super().delete(*args, **kwargs)