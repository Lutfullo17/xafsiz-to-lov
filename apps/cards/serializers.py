from rest_framework import serializers
from .models import Card


class CardSerializer(serializers.ModelSerializer):
    card_number = serializers.SerializerMethodField()
    
    class Meta:
        model = Card
        fields = ['id', 'card_number', 'expiry_date', 'balance', 'status', 'created_at']
        read_only_fields = ['id', 'balance', 'status', 'created_at']
    
    def get_card_number(self, obj) -> str:
        return f"**** **** **** {obj.card_number[-4:]}"


class CardDetailSerializer(serializers.ModelSerializer):
    card_number = serializers.SerializerMethodField()
    
    class Meta:
        model = Card
        fields = ['id', 'card_number', 'expiry_date', 'balance', 'status', 'failed_attempts', 'blocked_until', 'created_at']
        read_only_fields = ['id', 'balance', 'status', 'failed_attempts', 'blocked_until', 'created_at']
    
    def get_card_number(self, obj) -> str:
        return f"**** **** **** {obj.card_number[-4:]}"
