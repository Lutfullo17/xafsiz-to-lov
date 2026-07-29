from django.urls import path
from .views import register, verify_phone, login, login_confirm, profile

urlpatterns = [
    path('register/', register, name='register'),
    path('verify-phone/', verify_phone, name='verify-phone'),
    path('login/', login, name='login'),
    path('login/confirm/', login_confirm, name='login-confirm'),
    path('profile/', profile, name='profile'),
]
