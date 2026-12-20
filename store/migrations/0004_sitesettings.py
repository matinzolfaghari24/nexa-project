

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('store', '0003_productlike'),
    ]

    operations = [
        migrations.CreateModel(
            name='SiteSettings',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(default='Nexa Store', max_length=100, verbose_name='نام سایت')),
                ('tagline', models.CharField(blank=True, default='تجربه\u200cای ساده و مطمئن برای خرید محصولات دیجیتال', max_length=200, verbose_name='شعار سایت')),
                ('logo', models.ImageField(blank=True, upload_to='branding/', validators=[django.core.validators.FileExtensionValidator(['png', 'jpg', 'jpeg', 'webp'])], verbose_name='لوگو')),
                ('favicon', models.ImageField(blank=True, help_text='ترجیحاً تصویر مربع PNG بارگذاری کنید.', upload_to='branding/', validators=[django.core.validators.FileExtensionValidator(['png', 'jpg', 'jpeg', 'webp'])], verbose_name='آیکن تب مرورگر')),
                ('primary_color', models.CharField(default='#6750a4', max_length=7, validators=[django.core.validators.RegexValidator('\\A#[0-9a-fA-F]{6}\\Z', 'رنگ را با فرمت #RRGGBB وارد کنید.')], verbose_name='رنگ اصلی')),
            ],
            options={
                'verbose_name': 'تنظیمات سایت',
                'verbose_name_plural': 'تنظیمات سایت',
                'constraints': [models.CheckConstraint(condition=models.Q(('id', 1)), name='single_site_settings')],
            },
        ),
    ]
