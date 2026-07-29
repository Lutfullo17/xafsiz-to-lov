from django.db import IntegrityError, transaction
from django.conf import settings
import uuid
from .models import Payment
from apps.cards.models import Card
from apps.cards.services import CardService
from apps.otp.services import OTPService
from apps.audit.services import AuditService


class PaymentService:
    @staticmethod
    def create_card_payment(sender_card, receiver_card_number, amount, idempotency_key):
        try:
            receiver_card = Card.objects.get(card_number=receiver_card_number)

            if receiver_card.id == sender_card.id:
                return {'error': 'Sender and receiver cards must be different'}
            
            if receiver_card.status == 'BLOCKED':
                return {'error': 'Receiver card is blocked'}
            
            if not CardService.check_daily_limit(sender_card, amount):
                return {'error': 'Daily payment limit exceeded'}
            
            payment, created = Payment.objects.get_or_create(
                idempotency_key=idempotency_key,
                defaults={
                    'sender_card': sender_card,
                    'receiver_card': receiver_card,
                    'amount': amount,
                    'status': 'PENDING',
                },
            )
            if not created:
                if payment.sender_card_id != sender_card.id:
                    return {'error': 'Idempotency key is already in use'}
                return {'payment_id': payment.id, 'status': payment.status, 'message': 'Duplicate request returned existing payment'}
            
            OTPService.send_otp(sender_card.user, purpose='PAYMENT')
            
            AuditService.log_action(
                user=sender_card.user,
                action='CARD_PAYMENT_INITIATED',
                details=f'Payment {payment.id} to {receiver_card_number}'
            )
            
            return {'payment_id': payment.id, 'message': 'OTP sent to confirm payment'}
        
        except Card.DoesNotExist:
            return {'error': 'Receiver card not found'}
    
    @staticmethod
    def create_merchant_payment(sender_card, merchant, amount, idempotency_key):
        if not CardService.check_daily_limit(sender_card, amount):
            return {'error': 'Daily payment limit exceeded'}
        
        payment, created = Payment.objects.get_or_create(
            idempotency_key=idempotency_key,
            defaults={
                'sender_card': sender_card,
                'merchant': merchant,
                'amount': amount,
                'status': 'PENDING',
            },
        )
        if not created:
            if payment.sender_card_id != sender_card.id:
                return {'error': 'Idempotency key is already in use'}
            return {'payment_id': payment.id, 'status': payment.status, 'message': 'Duplicate request returned existing payment'}
        
        OTPService.send_otp(sender_card.user, purpose='PAYMENT')
        
        AuditService.log_action(
            user=sender_card.user,
            action='MERCHANT_PAYMENT_INITIATED',
            details=f'Payment {payment.id} to {merchant}'
        )
        
        return {'payment_id': payment.id, 'message': 'OTP sent to confirm payment'}
    
    @staticmethod
    @transaction.atomic
    def confirm_payment(payment_id, code, user):
        try:
            payment = Payment.objects.select_for_update().select_related('sender_card', 'receiver_card', 'sender_card__user').get(id=payment_id)
            
            if payment.status != 'PENDING':
                return {'error': 'Payment is not in pending status'}
            
            if payment.sender_card.user != user:
                return {'error': 'Unauthorized payment'}
            
            if not OTPService.verify_otp(user, code, purpose='PAYMENT'):
                CardService.record_failed_attempt(payment.sender_card)
                AuditService.log_action(
                    user=user,
                    action='PAYMENT_CONFIRM_FAILED',
                    details=f'Invalid OTP for payment {payment_id}'
                )
                return {'error': 'Invalid or expired OTP'}
            
            locked_cards = Card.objects.select_for_update().filter(id__in=[payment.sender_card_id, payment.receiver_card_id]).order_by('id')
            cards_by_id = {card.id: card for card in locked_cards}
            sender_card = cards_by_id[payment.sender_card_id]
            receiver_card = cards_by_id.get(payment.receiver_card_id)

            if CardService.is_card_blocked(sender_card):
                return {'error': 'Card is blocked'}

            if not CardService.check_daily_limit(sender_card, payment.amount):
                payment.status = 'FAILED'
                payment.save(update_fields=['status'])
                return {'error': 'Daily payment limit exceeded'}

            if sender_card.balance < payment.amount:
                payment.status = 'FAILED'
                payment.save()
                AuditService.log_action(
                    user=user,
                    action='PAYMENT_FAILED',
                    details=f'Insufficient balance for payment {payment_id}'
                )
                return {'error': 'Insufficient balance'}
            
            sender_card.balance -= payment.amount
            sender_card.save(update_fields=['balance'])
            
            if receiver_card:
                receiver_card.balance += payment.amount
                receiver_card.save(update_fields=['balance'])
            
            payment.status = 'SUCCESS'
            payment.save()
            
            AuditService.log_action(
                user=user,
                action='PAYMENT_SUCCESS',
                details=f'Payment {payment_id} completed successfully'
            )
            
            print(f"[Notification] Payment {payment_id} of {payment.amount} completed successfully")
            
            return {'message': 'Payment completed successfully', 'payment_id': payment.id}
        
        except Payment.DoesNotExist:
            return {'error': 'Payment not found'}
        except Exception as e:
            return {'error': str(e)}
