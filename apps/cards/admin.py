from django.contrib import admin
from .models import Card


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'card_number', 'balance', 'status', 'failed_attempts', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['card_number', 'user__phone']
    readonly_fields = ['id', 'pin_hash', 'created_at']
