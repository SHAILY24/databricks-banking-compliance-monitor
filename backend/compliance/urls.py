from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r"transactions", views.TransactionViewSet)
router.register(r"reviews", views.ComplianceReviewViewSet)
router.register(r"risk-rules", views.RiskRuleViewSet)
router.register(r"audit-logs", views.AuditLogViewSet)

urlpatterns = [
    path("", include(router.urls)),
    path("dashboard/", views.dashboard_stats, name="dashboard-stats"),
]
