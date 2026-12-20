from .models import SiteSettings


def site_settings(request):
    # نبود رکورد تنظیمات باعث خطا نمی‌شود؛ از پیش‌فرض‌های مدل استفاده می‌کنیم.
    settings = SiteSettings.objects.first() or SiteSettings()
    return {'site_settings': settings}
