from django.urls import path
from . import reports_views

urlpatterns = [
    path('stock-valuation/', reports_views.StockValuationReportView.as_view(), name='report-stock-valuation'),
    path('movements-summary/', reports_views.MovementsSummaryReportView.as_view(), name='report-movements-summary'),
    path('top-products/', reports_views.TopProductsReportView.as_view(), name='report-top-products'),
    path('supplier-spend/', reports_views.SupplierSpendReportView.as_view(), name='report-supplier-spend'),
]
