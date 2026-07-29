from .services import AuditService


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        if request.user.is_authenticated:
            ip_address = self.get_client_ip(request)
            device = self.get_device_info(request)
            
            AuditService.log_action(
                user=request.user,
                action='API_REQUEST',
                ip_address=ip_address,
                device=device,
                details=f"{request.method} {request.path}"
            )
        
        return response
    
    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    def get_device_info(self, request):
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        return user_agent[:255] if user_agent else 'Unknown'
