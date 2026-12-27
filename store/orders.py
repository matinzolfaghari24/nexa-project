from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import CartItem, Order, OrderDetail


def cart_snapshot(items):
    return [[item.pk, item.product_id, item.quantity, item.product.price] for item in items]


def checkout_signature(user, items):
    return signing.dumps({'user': user.pk, 'token': str(uuid4()), 'items': cart_snapshot(items)}, salt='checkout')


@transaction.atomic
def place_order(user, data):
    try:
        payload = signing.loads(data['checkout'], salt='checkout', max_age=1800)
    except signing.BadSignature:
        raise ValidationError('پیش‌فاکتور نامعتبر یا منقضی شده است؛ صفحه را دوباره باز کنید.')
    if payload['user'] != user.pk:
        raise ValidationError('پیش‌فاکتور متعلق به این کاربر نیست.')
    get_user_model().objects.select_for_update().get(pk=user.pk)
    existing = Order.objects.filter(user=user, checkout_token=payload['token']).first()
    if existing:
        return existing
    items = list(CartItem.objects.select_for_update().filter(user=user).select_related('product').order_by('pk'))
    if not items:
        raise ValidationError('سبد خرید شما خالی است.')
    if any(not item.product.is_available for item in items):
        raise ValidationError('یکی از محصولات ناموجود شده است؛ سبد خرید را بررسی کنید.')
    if cart_snapshot(items) != payload['items']:
        raise ValidationError('سبد خرید یا قیمت محصولات تغییر کرده است؛ پیش‌فاکتور را دوباره بررسی کنید.')
    order = Order.objects.create(user=user, checkout_token=payload['token'],
                                 **{key: data[key] for key in ['recipient', 'phone', 'address', 'postal_code']})
    OrderDetail.objects.bulk_create([
        OrderDetail(order=order, product=item.product, product_name=item.product.name,
                    quantity=item.quantity, price=item.product.price)
        for item in items
    ])
    CartItem.objects.filter(user=user, pk__in=[item.pk for item in items]).delete()
    return order
