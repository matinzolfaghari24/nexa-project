from django.db import models
from django.core.validators import RegexValidator, FileExtensionValidator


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
        # نام جدول قبلی حفظ می‌شود تا اطلاعات موجود جابه‌جا یا حذف نشوند.
        db_table = 'store_sitesettings'
        verbose_name = 'تنظیمات سایت'
        verbose_name_plural = 'تنظیمات سایت'
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name='single_site_settings')]
