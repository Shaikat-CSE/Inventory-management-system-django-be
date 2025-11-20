from rest_framework import status, generics, viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth import authenticate
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from datetime import timedelta
import uuid
import threading

from .models import User, Tenant, PasswordResetToken
from .serializers import (
    UserSerializer, UserCreateSerializer, UserUpdateSerializer, UserListSerializer,
    TenantSerializer, TenantCreateSerializer, TenantUpdateSerializer,
    LoginSerializer, PasswordChangeSerializer, ForgotPasswordSerializer,
    ResetPasswordSerializer, UserProfileSerializer
)
from .permissions import (
    IsSuperAdmin, IsTenantAdmin, CanManageUsers, CanManageTenantSettings,
    TenantObjectPermission
)


class LoginView(generics.GenericAPIView):
    """Login view for user authentication"""
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer
    
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = serializer.validated_data['user']
        
        # Update last login
        user.last_login = timezone.now()
        user.last_login_ip = self.get_client_ip(request)
        user.save()
        
        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'access_token': str(refresh.access_token),
            'refresh_token': str(refresh),
            'user': UserSerializer(user).data
        })
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class LogoutView(generics.GenericAPIView):
    """Logout view"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh_token')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
            
            return Response({'message': 'Successfully logged out'})
        except Exception as e:
            return Response({'error': 'Invalid token'}, status=status.HTTP_400_BAD_REQUEST)


class ForgotPasswordView(generics.GenericAPIView):
    """Forgot password view"""
    permission_classes = [AllowAny]
    serializer_class = ForgotPasswordSerializer
    
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        email = serializer.validated_data['email']
        user = User.objects.get(email=email, is_active=True)
        
        # Generate reset token
        token = str(uuid.uuid4())
        expires_at = timezone.now() + timedelta(hours=24)
        
        PasswordResetToken.objects.create(
            user=user,
            token=token,
            expires_at=expires_at
        )
        
        # Send email (in production, use proper email service)
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"
        
        # For development, just print the URL
        print(f"Password reset URL: {reset_url}")
        
        return Response({
            'message': 'Password reset email sent successfully'
        })


class ResetPasswordView(generics.GenericAPIView):
    """Reset password view"""
    permission_classes = [AllowAny]
    serializer_class = ResetPasswordSerializer
    
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        reset_token = serializer.validated_data['reset_token']
        new_password = serializer.validated_data['new_password']
        
        # Update user password
        user = reset_token.user
        user.set_password(new_password)
        user.save()
        
        # Mark token as used
        reset_token.is_used = True
        reset_token.save()
        
        return Response({
            'message': 'Password reset successfully'
        })


class ChangePasswordView(generics.GenericAPIView):
    """Change password view"""
    permission_classes = [IsAuthenticated]
    serializer_class = PasswordChangeSerializer
    
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = request.user
        new_password = serializer.validated_data['new_password']
        
        user.set_password(new_password)
        user.save()
        
        return Response({
            'message': 'Password changed successfully'
        })


class UserProfileView(generics.RetrieveUpdateAPIView):
    """User profile view"""
    permission_classes = [IsAuthenticated]
    serializer_class = UserProfileSerializer
    
    def get_object(self):
        return self.request.user


class TenantViewSet(viewsets.ModelViewSet):
    """ViewSet for tenant management"""
    queryset = Tenant.objects.all()
    serializer_class = TenantSerializer
    
    def get_serializer_class(self):
        if self.action == 'create':
            return TenantCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return TenantUpdateSerializer
        return TenantSerializer
    
    def get_permissions(self):
        if self.action == 'create':
            permission_classes = [IsSuperAdmin]
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [IsSuperAdmin | CanManageTenantSettings]
        else:
            permission_classes = [IsAuthenticated]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_super_admin or getattr(user, 'is_admin', False):
            return Tenant.objects.all()
        elif user.tenant:
            return Tenant.objects.filter(id=user.tenant.id)
        return Tenant.objects.none()


class UserViewSet(viewsets.ModelViewSet):
    """ViewSet for user management"""
    queryset = User.objects.all()
    serializer_class = UserSerializer
    
    def get_serializer_class(self):
        if self.action == 'create':
            return UserCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return UserUpdateSerializer
        elif self.action == 'list':
            return UserListSerializer
        return UserSerializer
    
    def get_permissions(self):
        if self.action == 'create':
            permission_classes = [IsSuperAdmin | IsTenantAdmin]
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [IsSuperAdmin | CanManageUsers]
        else:
            permission_classes = [IsAuthenticated]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_super_admin:
            return User.objects.all()
        elif user.tenant:
            return User.objects.filter(tenant=user.tenant)
        return User.objects.none()
    
    def perform_create(self, serializer):
        user = self.request.user
        if user.is_super_admin:
            # Super admin can create users for any tenant
            serializer.save()
        else:
            # Tenant admin can only create users for their tenant
            serializer.save(tenant=user.tenant)
    
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Activate/deactivate user"""
        user_obj = self.get_object()
        user_obj.is_active = not user_obj.is_active
        user_obj.save()
        
        return Response({
            'message': f'User {"activated" if user_obj.is_active else "deactivated"} successfully'
        })


class SuperAdminViewSet(viewsets.ModelViewSet):
    """ViewSet for super admin operations"""
    permission_classes = [IsSuperAdmin]
    
    @action(detail=False, methods=['get'])
    def system_stats(self, request):
        """Get system-wide statistics"""
        total_tenants = Tenant.objects.count()
        total_users = User.objects.count()
        active_tenants = Tenant.objects.filter(is_active=True).count()
        active_users = User.objects.filter(is_active=True).count()
        
        return Response({
            'total_tenants': total_tenants,
            'total_users': total_users,
            'active_tenants': active_tenants,
            'active_users': active_users,
        })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def current_user(request):
    """Get current user information"""
    serializer = UserSerializer(request.user)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def refresh_token(request):
    """Refresh JWT token"""
    try:
        refresh_token = request.data.get('refresh_token')
        if not refresh_token:
            return Response({'error': 'Refresh token is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        token = RefreshToken(refresh_token)
        return Response({
            'access_token': str(token.access_token),
        })
    except Exception as e:
        return Response({'error': 'Invalid refresh token'}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_stores(request):
    """Return stores visible to the current user.
    - super_admin and admin: all active stores
    - others: stores assigned via membership, or their single tenant if set
    """
    user = request.user
    if getattr(user, 'is_super_admin', False) or getattr(user, 'is_admin', False):
        tenants = Tenant.objects.filter(is_active=True)
    else:
        from .models import UserStoreMembership
        membership_ids = UserStoreMembership.objects.filter(user=user).values_list('tenant_id', flat=True)
        if membership_ids:
            tenants = Tenant.objects.filter(id__in=membership_ids, is_active=True)
        elif user.tenant_id:
            tenants = Tenant.objects.filter(id=user.tenant_id, is_active=True)
        else:
            tenants = Tenant.objects.none()
    serializer = TenantSerializer(tenants, many=True)
    return Response(serializer.data)