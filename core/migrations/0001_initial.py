

import django.core.validators
from django.db import migrations, models


def move_content_type(apps, schema_editor):

    apps.get_model('contenttypes', 'ContentType').objects.using(schema_editor.connection.alias).filter(
        app_label='store', model='sitesettings',
    ).update(app_label='core')


def reverse_content_type(apps, schema_editor):
    apps.get_model('contenttypes', 'ContentType').objects.using(schema_editor.connection.alias).filter(
        app_label='core', model='sitesettings',
    ).update(app_label='store')


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('store', '0004_sitesettings'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [

        migrations.SeparateDatabaseAndState(state_operations=[migrations.CreateModel(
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
                'db_table': 'store_sitesettings',
                'constraints': [models.CheckConstraint(condition=models.Q(('id', 1)), name='single_site_settings')],
            },
        )]),
        migrations.RunPython(move_content_type, reverse_content_type),
    ]
