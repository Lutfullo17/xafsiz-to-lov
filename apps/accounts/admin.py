from django.contrib import admin
from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ['id', 'full_name', 'phone', 'is_phone_verified', 'created_at']
    list_filter = ['is_phone_verified', 'created_at']
    search_fields = ['phone', 'full_name']
    readonly_fields = ['id', 'created_at']
