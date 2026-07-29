from django.urls import path
from .views import (
    create_card_payment,
    create_merchant_payment,
    confirm_payment,
    payment_history,
    payment_detail
)

urlpatterns = [
    path('card/', create_card_payment, name='create-card-payment'),
    path('merchant/', create_merchant_payment, name='create-merchant-payment'),
    path('confirm/', confirm_payment, name='confirm-payment'),
    path('history/', payment_history, name='payment-history'),
    path('<uuid:payment_id>/', payment_detail, name='payment-detail'),
]
