from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'categories', views.CategoryViewSet)
router.register(r'brands', views.BrandViewSet)
router.register(r'units', views.UnitViewSet)
router.register(r'products', views.ProductViewSet)
router.register(r'stock-movements', views.StockMovementViewSet)
router.register(r'transactions', views.TransactionViewSet)
router.register(r'customers', views.CustomerViewSet)
router.register(r'suppliers', views.SupplierViewSet)
router.register(r'purchase-orders', views.PurchaseOrderViewSet)
router.register(r'sales-orders', views.SalesOrderViewSet)
router.register(r'sales-returns', views.SalesReturnViewSet)

urlpatterns = [
    # Dashboard and stats
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('stats/', views.InventoryStatsView.as_view(), name='stats'),
    
    # Specialized endpoints
    path('low-stock-alerts/', views.LowStockAlertsView.as_view(), name='low-stock-alerts'),
    path('barcode-scan/', views.BarcodeScanView.as_view(), name='barcode-scan'),
    
    # Include router URLs
    path('', include(router.urls)),
]
