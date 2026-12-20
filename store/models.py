from django.db import models
from django.core.validators import RegexValidator, FileExtensionValidator


class Product(models.Model):
    # هر محصول یک ردیف در جدول دیتابیس خواهد بود.
    name = models.CharField('نام محصول', max_length=150)
    category = models.CharField('دسته‌بندی', max_length=100)
    description = models.TextField('توضیحات')
    price = models.PositiveBigIntegerField('قیمت به تومان')
    image = models.ImageField('عکس محصول', upload_to='products/', blank=True)
    is_available = models.BooleanField('موجود است', default=True)

    @property
    def like_count(self):
        # تعداد لایک از ردیف‌های واقعی دیتابیس محاسبه می‌شود.
        return self.likes.count()

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'محصول'
        verbose_name_plural = 'محصولات'
        ordering = ['id']


class CartItem(models.Model):
    # هر ردیف یعنی یک محصول در سبد یک کاربر، همراه با تعداد آن.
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
    # هر ردیف یعنی یک کاربر، یک محصول را پسندیده است.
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


class SiteSettings(models.Model):
    # شناسه همیشه ۱ است؛ سایت فقط یک مجموعه تنظیمات دارد.
    name = models.CharField('نام سایت', max_length=100, default='Nexa Store')
    tagline = models.CharField('شعار سایت', max_length=200, blank=True,
                               default='تجربه‌ای ساده و مطمئن برای خرید محصولات دیجیتال')
    logo = models.ImageField('لوگو', upload_to='branding/', blank=True,
                             validators=[FileExtensionValidator(['png', 'jpg', 'jpeg', 'webp'])])
    favicon = models.ImageField('آیکن تب مرورگر', upload_to='branding/', blank=True,
                                validators=[FileExtensionValidator(['png', 'jpg', 'jpeg', 'webp'])],
                                help_text='ترجیحاً تصویر مربع PNG بارگذاری کنید.')
    primary_color = models.CharField('رنگ اصلی', max_length=7, default='#6750a4',
                                    validators=[RegexValidator(r'\A#[0-9a-fA-F]{6}\Z', 'رنگ را با فرمت #RRGGBB وارد کنید.')])

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @property
    def primary_rgb(self):
        # MDUI رنگ را به شکل سه عدد RGB جداشده با کاما می‌خواهد.
        return ','.join(str(int(self.primary_color[i:i + 2], 16)) for i in (1, 3, 5))

    @property
    def on_primary(self):
        # از بین سیاه و سفید، رنگ با کنتراست بیشتر را انتخاب می‌کنیم.
        channels = [int(self.primary_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        luminance = sum(c * w for c, w in zip(linear, (0.2126, 0.7152, 0.0722)))
        return '#000000' if luminance > 0.179 else '#ffffff'

    @property
    def on_primary_rgb(self):
        return '0,0,0' if self.on_primary == '#000000' else '255,255,255'

    def __str__(self):
        return 'تنظیمات سایت'

    class Meta:
        verbose_name = 'تنظیمات سایت'
        verbose_name_plural = 'تنظیمات سایت'
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name='single_site_settings')]
