from django.contrib import admin
from django import forms
from .models import Product, ProductLike, SiteSettings


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'is_available', 'likes_total']
    list_filter = ['category', 'is_available']
    search_fields = ['name']


    @admin.display(description='تعداد لایک')
    def likes_total(self, obj):
        return obj.like_count


@admin.register(ProductLike)
class ProductLikeAdmin(admin.ModelAdmin):
    list_display = ['user', 'product']
    search_fields = ['user__username', 'product__name']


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
