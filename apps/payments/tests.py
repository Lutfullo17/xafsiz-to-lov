from decimal import Decimal
from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.cards.models import Card
from apps.cards.services import CardService
from apps.payments.models import Payment


@pytest.mark.django_db
class TestPaymentApi:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(
            phone='+998901112233', password='safe-password', full_name='Ali Valiyev'
        )
        self.user.is_phone_verified = True
        self.user.save(update_fields=['is_phone_verified'])
        self.sender = Card.objects.create(
            user=self.user,
            card_number='8600123412341234',
            expiry_date='12/30',
            pin_hash=CardService.hash_pin('1234'),
            balance=Decimal('250000.00'),
        )
        self.receiver = Card.objects.create(
            user=self.user,
            card_number='8600999988887777',
            expiry_date='12/30',
            pin_hash=CardService.hash_pin('4321'),
            balance=Decimal('1000.00'),
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    @patch('apps.payments.services.OTPService.send_otp')
    def test_card_payment_is_idempotent(self, send_otp):
        payload = {
            'sender_card': self.sender.card_number,
            'receiver_card': self.receiver.card_number,
            'amount': '50000.00',
        }
        headers = {'HTTP_IDEMPOTENCY_KEY': 'transfer-001'}

        first = self.client.post('/api/payments/card/', payload, format='json', **headers)
        second = self.client.post('/api/payments/card/', payload, format='json', **headers)

        assert first.status_code == 200
        assert second.status_code == 200
        assert first.data['payment_id'] == second.data['payment_id']
        assert Payment.objects.count() == 1
        assert send_otp.call_count == 1

    def test_payment_requires_idempotency_key(self):
        response = self.client.post(
            '/api/payments/card/',
            {'receiver_card': self.receiver.card_number, 'amount': '50000.00'},
            format='json',
        )
        assert response.status_code == 400
        assert Payment.objects.count() == 0

    def test_negative_payment_is_rejected(self):
        response = self.client.post(
            '/api/payments/merchant/',
            {'merchant': 'Electricity', 'amount': '-1.00'},
            format='json',
            HTTP_IDEMPOTENCY_KEY='merchant-001',
        )
        assert response.status_code == 400
        assert Payment.objects.count() == 0

    @patch('apps.payments.services.OTPService.verify_otp', return_value=True)
    def test_confirm_moves_balances_once(self, verify_otp):
        payment = Payment.objects.create(
            sender_card=self.sender,
            receiver_card=self.receiver,
            amount=Decimal('50000.00'),
            idempotency_key='transfer-002',
        )

        response = self.client.post(
            '/api/payments/confirm/',
            {'payment_id': str(payment.id), 'code': '123456'},
            format='json',
        )

        assert response.status_code == 200
        self.sender.refresh_from_db()
        self.receiver.refresh_from_db()
        payment.refresh_from_db()
        assert self.sender.balance == Decimal('200000.00')
        assert self.receiver.balance == Decimal('51000.00')
        assert payment.status == 'SUCCESS'
        assert verify_otp.called
