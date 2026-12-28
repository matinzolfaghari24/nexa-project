from django.contrib import admin
from django import forms
from .models import SiteSettings, Profile


class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = '__all__'
        widgets = {'primary_color': forms.TextInput(attrs={'type': 'color'})}


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    form = SiteSettingsForm
    list_display = ['name', 'primary_color']

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'avatar']
    readonly_fields = ['user', 'avatar']

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


from .models import PhoneIdentity


@admin.register(PhoneIdentity)
class PhoneIdentityAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone', 'verified_at']
    readonly_fields = ['user', 'phone', 'verified_at']
    search_fields = ['phone', 'user__username']

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
