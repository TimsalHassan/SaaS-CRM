from django.contrib import admin
from .models import Tenant, TenantUser, Lead, Deal, AuditLog

# Register your models here.
admin.site.register(Tenant)
admin.site.register(TenantUser)
admin.site.register(Lead)
admin.site.register(Deal)
admin.site.register(AuditLog)