from .models import SiteSettings


def site_settings(request):

    settings = SiteSettings.objects.first() or SiteSettings()
    return {'site_settings': settings}
