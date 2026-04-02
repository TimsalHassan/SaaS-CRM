from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (AuthViewSet, TenantViewSet, TenantUserViewSet, LeadViewSet, DealViewSet, AuditLogViewSet)

auth_router = DefaultRouter()
auth_router.register('', AuthViewSet, basename='auth')

tenant_router = DefaultRouter()
tenant_router.register('', TenantViewSet, basename='tenant')

tenant_users_router = DefaultRouter()
tenant_users_router.register('', TenantUserViewSet, basename='tenant-users')

leads_router = DefaultRouter()
leads_router.register('', LeadViewSet, basename='leads')

deals_router = DefaultRouter()
deals_router.register('', DealViewSet, basename='deals')

audit_logs_router = DefaultRouter()
audit_logs_router.register('', AuditLogViewSet, basename='audit-logs')

urlpatterns = [
    path('auth/', include(auth_router.urls)),
    path('tenant/', include(tenant_router.urls)),
    path('tenant/users/', include(tenant_users_router.urls)),
    path('leads/', include(leads_router.urls)),
    path('deals/', include(deals_router.urls)),
    path('audit-logs/', include(audit_logs_router.urls)),
]
