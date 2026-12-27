from django.db import models
from django.conf import settings
from uuid import uuid4


class Product(models.Model):

    name = models.CharField('نام محصول', max_length=150)
    category = models.CharField('دسته‌بندی', max_length=100)
    description = models.TextField('توضیحات')
    price = models.PositiveBigIntegerField('قیمت به تومان')
    image = models.ImageField('عکس محصول', upload_to='products/', blank=True)
    is_available = models.BooleanField('موجود است', default=True)

    @property
    def like_count(self):

        return self.likes.count()

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'محصول'
        verbose_name_plural = 'محصولات'
        ordering = ['id']


class CartItem(models.Model):

    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField('تعداد', default=1)

    @property
    def total_price(self):
        return self.product.price * self.quantity

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='unique_cart_product'),
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name='cart_quantity_positive'),
        ]
        ordering = ['id']


class ProductLike(models.Model):

    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='product_likes')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='likes')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='unique_product_like'),
        ]
        verbose_name = 'لایک محصول'
        verbose_name_plural = 'لایک‌های محصولات'

    def __str__(self):
        return f'{self.user} - {self.product}'


class Order(models.Model):
    class Status(models.TextChoices):
        REGISTERED = 'registered', 'ثبت‌شده'
        PROCESSING = 'processing', 'در حال آماده‌سازی'
        SHIPPED = 'shipped', 'ارسال‌شده'
        DELIVERED = 'delivered', 'تحویل‌شده'
        CANCELLED = 'cancelled', 'لغوشده'

    class Delivery(models.TextChoices):
        PICKUP = 'pickup', 'دریافت حضوری'
        POST = 'post', 'ارسال با پست'
        COURIER = 'courier', 'ارسال با پیک'

    class Gateway(models.TextChoices):
        MELLAT = 'mellat', 'بانک ملت'
        SAMAN = 'saman', 'سامان'
        ZARINPAL = 'zarinpal', 'زرین‌پال'

    buyer_first_name = models.CharField('نام خریدار', max_length=150, blank=True, default='')
    buyer_last_name = models.CharField('نام خانوادگی خریدار', max_length=150, blank=True, default='')
    payment_gateway = models.CharField('درگاه انتخاب‌شده', max_length=20, choices=Gateway.choices, blank=True, default='')
    delivery_method = models.CharField('روش دریافت', max_length=12, choices=Delivery.choices, default=Delivery.POST)
    payment_is_demo = models.BooleanField('پرداخت شبیه‌سازی‌شده', default=False, editable=False)
    status = models.CharField('وضعیت سفارش', max_length=20, choices=Status.choices, default=Status.REGISTERED)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='orders')
    recipient = models.CharField('نام گیرنده', max_length=150)
    phone = models.CharField('شماره تماس', max_length=11)
    address = models.TextField('آدرس')
    postal_code = models.CharField('کد پستی', max_length=10)
    created_at = models.DateTimeField('زمان ثبت', auto_now_add=True)
    paid_at = models.DateTimeField('زمان پرداخت', null=True, blank=True, editable=False)
    checkout_token = models.UUIDField(default=uuid4, unique=True, editable=False)
    products = models.ManyToManyField(Product, through='OrderDetail', related_name='orders')

    @property
    def is_paid(self):
        return self.paid_at is not None

    @property
    def total_price(self):
        return sum(detail.total_price for detail in self.details.all())

    def __str__(self):
        return f'سفارش {self.pk}'

    class Meta:
        ordering = ['-created_at', '-id']
        verbose_name = 'سفارش'
        verbose_name_plural = 'سفارش‌ها'
        constraints = [models.CheckConstraint(condition=models.Q(status__in=['registered', 'processing', 'shipped', 'delivered', 'cancelled']), name='valid_order_status'), models.CheckConstraint(condition=models.Q(delivery_method__in=['pickup', 'post', 'courier']), name='valid_delivery_method')]


class OrderDetail(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='details')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    product_name = models.CharField('نام محصول هنگام سفارش', max_length=150)
    quantity = models.PositiveIntegerField('تعداد')
    price = models.PositiveBigIntegerField('قیمت واحد هنگام سفارش')

    @property
    def total_price(self):
        return self.quantity * self.price

    class Meta:
        ordering = ['id']
        verbose_name = 'جزئیات سفارش'
        verbose_name_plural = 'جزئیات سفارش'
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name='order_quantity_positive'),
            models.UniqueConstraint(fields=['order', 'product'], name='unique_order_product'),
        ]


class Address(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='addresses')
    title = models.CharField('عنوان آدرس', max_length=60)
    recipient = models.CharField('نام گیرنده', max_length=150)
    phone = models.CharField('شماره موبایل', max_length=11)
    address = models.TextField('آدرس کامل')
    postal_code = models.CharField('کد پستی', max_length=10)

    def __str__(self):
        return f'{self.title} — {self.recipient}'

    class Meta:
        ordering = ['id']
        verbose_name = 'آدرس'
        verbose_name_plural = 'آدرس‌ها'
