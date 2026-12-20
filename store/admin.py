from django.contrib import admin
from .models import Product, ProductLike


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
