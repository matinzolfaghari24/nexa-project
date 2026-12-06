from pathlib import Path
from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from store.models import Product


class Command(BaseCommand):
    help = 'افزودن سه محصول نمونه با تصویر آموزشی (قیمت‌ها واقعی نیستند)'

    def handle(self, *args, **options):
        samples = [
            ('لپ‌تاپ ایسوس', 'لپ‌تاپ', 'مناسب برای کارهای روزمره و پروژه‌های دانشجویی.\nحافظه رم: ۱۶ گیگابایت\nحافظه داخلی: ۵۱۲ گیگابایت', 42500000, True, 'laptop.png'),
            ('سامسونگ Galaxy A55', 'موبایل', 'گوشی مناسب استفاده روزمره.\nحافظه داخلی: ۲۵۶ گیگابایت\nحافظه رم: ۸ گیگابایت', 24800000, True, 'phone.png'),
            ('هدفون بی‌سیم سونی', 'لوازم جانبی', 'مناسب برای موسیقی و کلاس آنلاین.\nنوع اتصال: بی‌سیم', 18900000, False, 'headphones.png'),
        ]
        for name, category, description, price, available, filename in samples:
            # اجرای دوباره این دستور، محصول تکراری ایجاد نمی‌کند.
            product, created = Product.objects.get_or_create(
                name=name,
                defaults={'category': category, 'description': description,
                          'price': price, 'is_available': available},
            )
            if created:
                path = Path(settings.BASE_DIR) / 'static/images/samples' / filename
                with path.open('rb') as image:
                    product.image.save(filename, File(image))
        self.stdout.write(self.style.SUCCESS('محصولات نمونه آماده‌اند.'))
