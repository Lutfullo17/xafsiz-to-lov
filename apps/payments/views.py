from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiExample
from .models import Payment
from .serializers import (
    PaymentSerializer, 
    CreateCardPaymentSerializer, 
    CreateMerchantPaymentSerializer,
    ConfirmPaymentSerializer
)
from .services import PaymentService
from apps.cards.models import Card
from apps.cards.services import CardService


@extend_schema(
    summary="Create card-to-card payment",
    request=CreateCardPaymentSerializer,
    responses={200: dict},
    examples=[
        OpenApiExample(
            "Card Payment Example",
            value={"receiver_card": "8600999988887777", "amount": 100000}
        )
    ]
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_card_payment(request):
    idempotency_key = request.headers.get('Idempotency-Key')
    if not idempotency_key or len(idempotency_key) > 255:
        return Response({'error': 'Idempotency-Key header is required (max 255 characters)'}, status=status.HTTP_400_BAD_REQUEST)
    serializer = CreateCardPaymentSerializer(data=request.data)
    if serializer.is_valid():
        receiver_card = serializer.validated_data['receiver_card']
        sender_card_number = serializer.validated_data.get('sender_card')
        amount = serializer.validated_data['amount']
        
        try:
            sender_card = Card.objects.filter(
                user=request.user,
                status='ACTIVE',
                **({'card_number': sender_card_number} if sender_card_number else {})
            ).first()
            if not sender_card:
                return Response(
                    {'error': 'No active card found'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if CardService.is_card_blocked(sender_card):
                return Response(
                    {'error': 'Card is blocked'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            result = PaymentService.create_card_payment(sender_card, receiver_card, amount, idempotency_key)
            
            if 'error' in result:
                return Response(result, status=status.HTTP_400_BAD_REQUEST)
            
            return Response(result, status=status.HTTP_200_OK)
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Create merchant payment",
    request=CreateMerchantPaymentSerializer,
    responses={200: dict},
    examples=[
        OpenApiExample(
            "Merchant Payment Example",
            value={"merchant": "Electricity", "amount": 50000}
        )
    ]
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_merchant_payment(request):
    idempotency_key = request.headers.get('Idempotency-Key')
    if not idempotency_key or len(idempotency_key) > 255:
        return Response({'error': 'Idempotency-Key header is required (max 255 characters)'}, status=status.HTTP_400_BAD_REQUEST)
    serializer = CreateMerchantPaymentSerializer(data=request.data)
    if serializer.is_valid():
        merchant = serializer.validated_data.get('merchant')
        merchant_id = serializer.validated_data.get('merchant_id')
        sender_card_number = serializer.validated_data.get('sender_card')
        amount = serializer.validated_data['amount']
        
        if not merchant and not merchant_id:
            return Response(
                {'error': 'Either merchant or merchant_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        merchant_name = merchant or f"Merchant_{merchant_id}"
        
        try:
            sender_card = Card.objects.filter(
                user=request.user,
                status='ACTIVE',
                **({'card_number': sender_card_number} if sender_card_number else {})
            ).first()
            if not sender_card:
                return Response(
                    {'error': 'No active card found'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if CardService.is_card_blocked(sender_card):
                return Response(
                    {'error': 'Card is blocked'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            result = PaymentService.create_merchant_payment(sender_card, merchant_name, amount, idempotency_key)
            
            if 'error' in result:
                return Response(result, status=status.HTTP_400_BAD_REQUEST)
            
            return Response(result, status=status.HTTP_200_OK)
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Confirm payment with OTP",
    request=ConfirmPaymentSerializer,
    responses={200: dict}
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def confirm_payment(request):
    serializer = ConfirmPaymentSerializer(data=request.data)
    if serializer.is_valid():
        payment_id = serializer.validated_data['payment_id']
        code = serializer.validated_data['code']
        
        result = PaymentService.confirm_payment(payment_id, code, request.user)
        
        if 'error' in result:
            return Response(result, status=status.HTTP_400_BAD_REQUEST)
        
        return Response(result, status=status.HTTP_200_OK)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Get payment history",
    responses={200: PaymentSerializer(many=True)}
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def payment_history(request):
    payments = Payment.objects.filter(sender_card__user=request.user)
    serializer = PaymentSerializer(payments, many=True)
    return Response(serializer.data)


@extend_schema(
    summary="Get payment details",
    responses={200: PaymentSerializer}
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def payment_detail(request, payment_id):
    try:
        payment = Payment.objects.get(id=payment_id, sender_card__user=request.user)
        serializer = PaymentSerializer(payment)
        return Response(serializer.data)
    except Payment.DoesNotExist:
        return Response(
            {'error': 'Payment not found'},
            status=status.HTTP_404_NOT_FOUND
        )
