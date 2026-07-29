from .models import AuditLog


class AuditService:
    @staticmethod
    def log_action(user, action, ip_address=None, device=None, details=None):
        AuditLog.objects.create(
            user=user,
            action=action,
            ip_address=ip_address,
            device=device,
            details=details
        )
