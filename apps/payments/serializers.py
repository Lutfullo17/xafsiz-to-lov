from rest_framework import serializers
from .models import Payment
from apps.cards.serializers import CardSerializer


class PaymentSerializer(serializers.ModelSerializer):
    sender_card = CardSerializer(read_only=True)
    receiver_card = CardSerializer(read_only=True)
    
    class Meta:
        model = Payment
        fields = ['id', 'sender_card', 'receiver_card', 'merchant', 'amount', 'status', 'created_at']
        read_only_fields = ['id', 'status', 'created_at']


class CreateCardPaymentSerializer(serializers.Serializer):
    sender_card = serializers.CharField(max_length=16, required=False)
    receiver_card = serializers.CharField(max_length=16)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=1)


class CreateMerchantPaymentSerializer(serializers.Serializer):
    sender_card = serializers.CharField(max_length=16, required=False)
    merchant = serializers.CharField(max_length=100, required=False)
    merchant_id = serializers.IntegerField(required=False)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=1)


class ConfirmPaymentSerializer(serializers.Serializer):
    payment_id = serializers.UUIDField()
    code = serializers.CharField(max_length=6)
