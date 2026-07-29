from django.utils import timezone
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from .models import Card


class CardService:
    @staticmethod
    def hash_pin(pin: str) -> str:
        return make_password(pin)
    
    @staticmethod
    def verify_pin(card: Card, pin: str) -> bool:
        if card.status == 'BLOCKED':
            if card.blocked_until and timezone.now() < card.blocked_until:
                return False
            else:
                card.status = 'ACTIVE'
                card.failed_attempts = 0
                card.blocked_until = None
                card.save()
        
        if check_password(pin, card.pin_hash):
            card.failed_attempts = 0
            card.save()
            return True
        return False
    
    @staticmethod
    def record_failed_attempt(card: Card):
        card.failed_attempts += 1
        max_attempts = getattr(settings, 'MAX_FAILED_ATTEMPTS', 3)
        
        if card.failed_attempts >= max_attempts:
            card.status = 'BLOCKED'
            block_minutes = getattr(settings, 'CARD_BLOCK_MINUTES', 30)
            card.blocked_until = timezone.now() + timedelta(minutes=block_minutes)
        
        card.save()
    
    @staticmethod
    def is_card_blocked(card: Card) -> bool:
        if card.status == 'BLOCKED':
            if card.blocked_until and timezone.now() < card.blocked_until:
                return True
            else:
                card.status = 'ACTIVE'
                card.failed_attempts = 0
                card.blocked_until = None
                card.save()
        return False
    
    @staticmethod
    def get_daily_spent(card: Card) -> float:
        from apps.payments.models import Payment
        from django.utils import timezone
        from datetime import datetime
        
        today = timezone.now().date()
        payments = Payment.objects.filter(
            sender_card=card,
            status='SUCCESS',
            created_at__date=today
        )
        return sum(payment.amount for payment in payments)
    
    @staticmethod
    def check_daily_limit(card: Card, amount: float) -> bool:
        daily_limit = getattr(settings, 'DAILY_PAYMENT_LIMIT', 5000000)
        daily_spent = CardService.get_daily_spent(card)
        return (daily_spent + amount) <= daily_limit
