

from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Product',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150, verbose_name='نام محصول')),
                ('category', models.CharField(max_length=100, verbose_name='دسته\u200cبندی')),
                ('description', models.TextField(verbose_name='توضیحات')),
                ('price', models.PositiveBigIntegerField(verbose_name='قیمت به تومان')),
                ('image', models.ImageField(blank=True, upload_to='products/', verbose_name='عکس محصول')),
                ('is_available', models.BooleanField(default=True, verbose_name='موجود است')),
            ],
            options={
                'verbose_name': 'محصول',
                'verbose_name_plural': 'محصولات',
                'ordering': ['id'],
            },
        ),
    ]
