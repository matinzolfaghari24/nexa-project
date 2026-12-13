from django.db import models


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
