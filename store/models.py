from django.db import models


class Product(models.Model):
    # هر محصول یک ردیف در جدول دیتابیس خواهد بود.
    name = models.CharField('نام محصول', max_length=150)
    category = models.CharField('دسته‌بندی', max_length=100)
    description = models.TextField('توضیحات')
    price = models.PositiveBigIntegerField('قیمت به تومان')
    image = models.ImageField('عکس محصول', upload_to='products/', blank=True)
    is_available = models.BooleanField('موجود است', default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'محصول'
        verbose_name_plural = 'محصولات'
        ordering = ['id']
