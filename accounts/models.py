from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.core.validators import MinLengthValidator


class UserManager(BaseUserManager):
    def create_user(self, email, first_name, last_name, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, first_name=first_name, last_name=last_name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, first_name, last_name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'super_admin')

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, first_name, last_name, password, **extra_fields)


class Tenant(models.Model):
    """
    Tenant model representing a business/store in the multi-tenant system.
    Only Super Admins can create tenants.
    """
    name = models.CharField(max_length=255, unique=True)
    domain = models.CharField(max_length=255, unique=True, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'tenants'
        verbose_name = 'Tenant'
        verbose_name_plural = 'Tenants'

    def __str__(self):
        return self.name


class User(AbstractUser):
    """
    Custom User model with tenant association and role-based access control.
    """
    ROLE_CHOICES = [
        ('super_admin', 'Super Admin'),
        ('admin', 'Admin'),
        ('manager', 'Manager'),
        ('staff', 'Staff'),
    ]

    # Remove username field and use email as primary identifier
    username = None
    email = models.EmailField(unique=True)
    
    objects = UserManager()
    
    # Tenant association (null for super admin)
    tenant = models.ForeignKey(
        Tenant, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='users'
    )

    # Multi-store membership (for users who can access multiple stores)
    stores = models.ManyToManyField(
        Tenant,
        through='UserStoreMembership',
        related_name='members',
        blank=True,
    )
    
    # Role-based access control
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='staff'
    )
    
    # Additional fields
    phone = models.CharField(max_length=20, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    last_login_ip = models.GenericIPAddressField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Use email as username field
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return f"{self.email} ({self.get_role_display()})"

    def save(self, *args, **kwargs):
        # Use Django's default password hashing instead of bcrypt
        super().save(*args, **kwargs)

    def check_password(self, raw_password):
        """Check password using Django's default hashing"""
        return super().check_password(raw_password)

    @property
    def is_super_admin(self):
        return self.role == 'super_admin'

    @property
    def is_admin(self):
        return self.role == 'admin'

    @property
    def is_manager(self):
        return self.role == 'manager'

    @property
    def is_staff_member(self):
        return self.role == 'staff'

    def has_tenant_permission(self, permission_type):
        """
        Check if user has permission for tenant-level operations
        """
        if self.is_super_admin:
            return True
        
        if not self.tenant:
            return False
            
        if permission_type == 'manage_users':
            return self.role in ['admin']
        elif permission_type == 'manage_inventory':
            return self.role in ['admin', 'manager', 'staff']
        elif permission_type == 'manage_settings':
            return self.role in ['admin']
        elif permission_type == 'view_reports':
            return self.role in ['admin', 'manager']
        
        return False


class UserStoreMembership(models.Model):
    """Join table for user-to-store assignments (multi-store access)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'user_store_memberships'
        unique_together = [('user', 'tenant')]

    def __str__(self):
        return f"{self.user.email} -> {self.tenant.name}"


class UserSession(models.Model):
    """
    Track user sessions for security and audit purposes
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sessions')
    session_key = models.CharField(max_length=40, unique=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'user_sessions'

    def __str__(self):
        return f"{self.user.email} - {self.session_key}"


class PasswordResetToken(models.Model):
    """
    Store password reset tokens for forgot password functionality
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_tokens')
    token = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    class Meta:
        db_table = 'password_reset_tokens'

    def __str__(self):
        return f"{self.user.email} - {self.token[:10]}..."

    @property
    def is_expired(self):
        from django.utils import timezone
        return timezone.now() > self.expires_at
