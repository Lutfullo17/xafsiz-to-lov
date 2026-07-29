from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'action', 'ip_address', 'device', 'created_at']
    list_filter = ['action', 'created_at']
    search_fields = ['user__phone', 'action', 'ip_address']
    readonly_fields = ['id', 'created_at']
