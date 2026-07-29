from django.utils import timezone
from datetime import timedelta
from django.conf import settings
import secrets
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from .models import OTP


class OTPService:
    @staticmethod
    def generate_code() -> str:
        return f'{secrets.randbelow(1_000_000):06d}'
    
    @staticmethod
    def send_otp(user, purpose: str = 'LOGIN') -> OTP:
        expire_minutes = getattr(settings, 'OTP_EXPIRE_MINUTES', 2)
        
        OTP.objects.filter(
            user=user,
            purpose=purpose,
            is_used=False
        ).update(is_used=True)
        
        code = OTPService.generate_code()
        expires_at = timezone.now() + timedelta(minutes=expire_minutes)
        
        otp = OTP.objects.create(
            user=user,
            code=make_password(code),
            purpose=purpose,
            expires_at=expires_at
        )
        
        return otp
    
    @staticmethod
    def verify_otp(user, code: str, purpose: str = 'LOGIN') -> bool:
        try:
            with transaction.atomic():
                otp = OTP.objects.select_for_update().filter(
                user=user,
                purpose=purpose,
                is_used=False
            ).first()
            
                if not otp or not check_password(code, otp.code):
                    return False
            
                if otp.is_expired():
                    otp.is_used = True
                    otp.save(update_fields=['is_used'])
                    return False
            
                otp.is_used = True
                otp.save(update_fields=['is_used'])
                return True
        except Exception:
            return False
