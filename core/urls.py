from django.urls import path
from . import views, otp_views

app_name = 'core'

urlpatterns = [
    path('auth/otp/', otp_views.otp_page, name='otp'),
    path('auth/otp/status/', otp_views.otp_status, name='otp_status'),
    path('auth/otp/send/', otp_views.otp_send, name='otp_send'),
    path('auth/otp/verify/', otp_views.otp_verify, name='otp_verify'),
    path('auth/otp/change/', otp_views.otp_change_phone, name='otp_change'),
    path('profile/', views.profile, name='profile'),
    path('profile/delete-avatar/', views.delete_avatar, name='delete_avatar'),
]
