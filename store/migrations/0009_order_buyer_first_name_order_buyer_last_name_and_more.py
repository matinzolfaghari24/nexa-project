from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('store', '0008_address_order_delivery_method_order_payment_is_demo_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='buyer_first_name',
            field=models.CharField(blank=True, default='', max_length=150, verbose_name='نام خریدار'),
        ),
        migrations.AddField(
            model_name='order',
            name='buyer_last_name',
            field=models.CharField(blank=True, default='', max_length=150, verbose_name='نام خانوادگی خریدار'),
        ),
        migrations.AddField(
            model_name='order',
            name='payment_gateway',
            field=models.CharField(blank=True, choices=[('mellat', 'بانک ملت'), ('saman', 'سامان'), ('zarinpal', 'زرین\u200cپال')], default='', max_length=20, verbose_name='درگاه انتخاب\u200cشده'),
        ),
    ]
