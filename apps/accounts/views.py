from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema, OpenApiExample
from .models import User
from .serializers import (
    RegisterSerializer, 
    VerifyPhoneSerializer, 
    LoginSerializer, 
    LoginConfirmSerializer
)
from apps.otp.services import OTPService
from apps.cards.models import Card
from apps.cards.services import CardService


@extend_schema(
    summary="Register new user",
    request=RegisterSerializer,
    responses={201: RegisterSerializer},
    examples=[
        OpenApiExample(
            "Register Example",
            value={"full_name": "Ali", "phone": "+998901112233", "password": "12345678"}
        )
    ]
)
@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        OTPService.send_otp(user, purpose='LOGIN')
        return Response(
            {'message': 'User registered. OTP sent to verify phone.'},
            status=status.HTTP_201_CREATED
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Verify phone number with OTP",
    request=VerifyPhoneSerializer,
    responses={200: dict}
)
@api_view(['POST'])
@permission_classes([AllowAny])
def verify_phone(request):
    serializer = VerifyPhoneSerializer(data=request.data)
    if serializer.is_valid():
        phone = serializer.validated_data['phone']
        code = serializer.validated_data['code']
        
        try:
            user = User.objects.get(phone=phone)
            if OTPService.verify_otp(user, code, purpose='LOGIN'):
                user.is_phone_verified = True
                user.save()
                return Response({'message': 'Phone verified successfully'})
            return Response(
                {'error': 'Invalid or expired OTP'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Login with card credentials",
    request=LoginSerializer,
    responses={200: dict},
    examples=[
        OpenApiExample(
            "Login Example",
            value={"card_number": "8600123412341234", "expiry_date": "12/30", "pin": "1234"}
        )
    ]
)
@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    serializer = LoginSerializer(data=request.data)
    if serializer.is_valid():
        card_number = serializer.validated_data['card_number']
        expiry_date = serializer.validated_data['expiry_date']
        pin = serializer.validated_data['pin']
        
        try:
            card = Card.objects.get(card_number=card_number, expiry_date=expiry_date)

            if not card.user.is_phone_verified:
                return Response(
                    {'error': 'Phone number is not verified'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            if card.status == 'BLOCKED':
                return Response(
                    {'error': 'Card is blocked. Please contact support.'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            if CardService.verify_pin(card, pin):
                OTPService.send_otp(card.user, purpose='LOGIN')
                return Response({'message': 'OTP sent', 'phone': card.user.phone})
            
            CardService.record_failed_attempt(card)
            return Response(
                {'error': 'Invalid card credentials'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Card.DoesNotExist:
            return Response(
                {'error': 'Card not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Confirm login with OTP",
    request=LoginConfirmSerializer,
    responses={200: dict}
)
@api_view(['POST'])
@permission_classes([AllowAny])
def login_confirm(request):
    serializer = LoginConfirmSerializer(data=request.data)
    if serializer.is_valid():
        phone = serializer.validated_data['phone']
        code = serializer.validated_data['code']
        
        try:
            user = User.objects.get(phone=phone)
            if OTPService.verify_otp(user, code, purpose='LOGIN'):
                refresh = RefreshToken.for_user(user)
                return Response({
                    'access': str(refresh.access_token),
                    'refresh': str(refresh)
                })
            return Response(
                {'error': 'Invalid or expired OTP'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Get current user profile",
    responses={200: RegisterSerializer}
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def profile(request):
    serializer = RegisterSerializer(request.user)
    return Response(serializer.data)
