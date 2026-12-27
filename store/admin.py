from django.contrib import admin
from django.utils import timezone
from .models import Product, ProductLike, Order, OrderDetail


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


class OrderDetailInline(admin.TabularInline):
    model = OrderDetail
    fields = ['product', 'product_name', 'quantity', 'price']
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'recipient', 'status', 'created_at', 'paid_at', 'total_price']
    list_filter = ['status', 'paid_at', 'created_at']
    list_editable = ['status']
    search_fields = ['recipient', 'user__username', 'phone']
    readonly_fields = ['user', 'buyer_first_name', 'buyer_last_name', 'payment_gateway', 'recipient', 'phone', 'address', 'postal_code', 'created_at', 'paid_at', 'payment_is_demo', 'delivery_method', 'checkout_token', 'total_price']
    exclude = ['products']
    inlines = [OrderDetailInline]
    actions = ['confirm_payment']

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description='تأیید دریافت پرداخت سفارش‌های انتخاب‌شده', permissions=['change'])
    def confirm_payment(self, request, queryset):
        count = queryset.filter(paid_at__isnull=True).update(paid_at=timezone.now())
        self.message_user(request, f'پرداخت {count} سفارش تأیید شد.')
