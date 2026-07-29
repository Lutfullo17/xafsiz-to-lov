from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['id', 'sender_card', 'receiver_card', 'merchant', 'amount', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['id', 'sender_card__card_number', 'receiver_card__card_number', 'merchant']
    readonly_fields = ['id', 'created_at']
