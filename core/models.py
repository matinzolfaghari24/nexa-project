from django.conf import settings
from uuid import uuid4
from django.db import models
from django.core.validators import RegexValidator, FileExtensionValidator


class SiteSettings(models.Model):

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

    def __str__(self):
        return 'تنظیمات سایت'

    class Meta:

        db_table = 'store_sitesettings'
        verbose_name = 'تنظیمات سایت'
        verbose_name_plural = 'تنظیمات سایت'
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name='single_site_settings')]


def avatar_path(instance, filename):
    return f'profiles/{instance.user_id}/{uuid4().hex}.png'


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField('عکس پروفایل', upload_to=avatar_path, blank=True)

    def __str__(self):
        return str(self.user)

    class Meta:
        verbose_name = 'پروفایل کاربر'
        verbose_name_plural = 'پروفایل کاربران'


class PhoneIdentity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='phone_identity')
    phone = models.CharField('شماره تأییدشده', max_length=11, unique=True)
    verified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'شماره تأییدشده'
        verbose_name_plural = 'شماره‌های تأییدشده'


class OTPChallenge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    phone = models.CharField(max_length=11, db_index=True)
    purpose = models.CharField(max_length=10, choices=[('login', 'ورود'), ('link', 'اتصال شماره')])
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE)
    browser_id = models.UUIDField()
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    resend_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    sent = models.BooleanField(default=False)


class OTPThrottle(models.Model):
    key = models.CharField(max_length=100, unique=True)
    window_start = models.DateTimeField()
    count = models.PositiveIntegerField(default=0)
    last_sent_at = models.DateTimeField(null=True, blank=True)
