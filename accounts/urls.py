from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'tenants', views.TenantViewSet)
router.register(r'users', views.UserViewSet)
router.register(r'super-admin', views.SuperAdminViewSet, basename='super-admin')

urlpatterns = [
    # Authentication endpoints
    path('auth/login/', views.LoginView.as_view(), name='login'),
    path('auth/logout/', views.LogoutView.as_view(), name='logout'),
    path('auth/forgot-password/', views.ForgotPasswordView.as_view(), name='forgot-password'),
    path('auth/reset-password/', views.ResetPasswordView.as_view(), name='reset-password'),
    path('auth/change-password/', views.ChangePasswordView.as_view(), name='change-password'),
    path('auth/refresh/', views.refresh_token, name='refresh-token'),
    
    # User profile
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('current-user/', views.current_user, name='current-user'),

    # Store visibility
    path('accounts/my-stores/', views.my_stores, name='my-stores'),
    
    # Include router URLs
    path('', include(router.urls)),
]
