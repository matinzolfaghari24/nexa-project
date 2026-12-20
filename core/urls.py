from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('profile/', views.profile, name='profile'),
    path('profile/delete-avatar/', views.delete_avatar, name='delete_avatar'),
]
