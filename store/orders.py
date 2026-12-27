from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import CartItem, Order, OrderDetail, Address


def cart_snapshot(items):
    return [[item.pk, item.product_id, item.quantity, item.product.price] for item in items]


def checkout_signature(user, items, delivery=None):
    return signing.dumps({'user': user.pk, 'token': str(uuid4()), 'items': cart_snapshot(items),
                          'delivery': delivery}, salt='checkout')


def address_snapshot(address, method):
    return {'delivery_method': method, 'address_id': address.pk,
            'recipient': address.recipient, 'phone': address.phone,
            'address': address.address, 'postal_code': address.postal_code}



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
    if not user.first_name.strip() or not user.last_name.strip():
        raise ValidationError('ابتدا نام و نام خانوادگی خریدار را تکمیل کنید.')
    delivery = payload.get('delivery')
    if not delivery:
        raise ValidationError('ابتدا روش دریافت و آدرس را انتخاب کنید.')
    if delivery:
        if delivery['delivery_method'] not in Order.Delivery.values:
            raise ValidationError('روش دریافت نامعتبر است.')
        if delivery['delivery_method'] != Order.Delivery.PICKUP:
            address = Address.objects.filter(user=user, pk=delivery.get('address_id')).first()
            if not address or address_snapshot(address, delivery['delivery_method']) != delivery:
                raise ValidationError('آدرس تغییر کرده یا حذف شده است؛ دوباره آدرس را انتخاب کنید.')
        data = {**data, **delivery}
    items = list(CartItem.objects.select_for_update().filter(user=user).select_related('product').order_by('pk'))
    if not items:
        raise ValidationError('سبد خرید شما خالی است.')
    if any(not item.product.is_available for item in items):
        raise ValidationError('یکی از محصولات ناموجود شده است؛ سبد خرید را بررسی کنید.')
    if cart_snapshot(items) != payload['items']:
        raise ValidationError('سبد خرید یا قیمت محصولات تغییر کرده است؛ پیش‌فاکتور را دوباره بررسی کنید.')
    order = Order.objects.create(user=user, checkout_token=payload['token'],
                                 buyer_first_name=user.first_name.strip(), buyer_last_name=user.last_name.strip(),
                                 delivery_method=data.get('delivery_method', Order.Delivery.POST),
                                 **{key: data[key] for key in ['recipient', 'phone', 'address', 'postal_code']})
    OrderDetail.objects.bulk_create([
        OrderDetail(order=order, product=item.product, product_name=item.product.name,
                    quantity=item.quantity, price=item.product.price)
        for item in items
    ])
    CartItem.objects.filter(user=user, pk__in=[item.pk for item in items]).delete()
    return order
