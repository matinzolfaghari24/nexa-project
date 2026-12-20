from django.test import TestCase
from django.urls import reverse
from django.db import IntegrityError, transaction
from django.contrib.auth.models import User
from django.contrib.admin.sites import AdminSite
from store.models import Product
from .models import SiteSettings
from .admin import SiteSettingsAdmin, SiteSettingsForm
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, override_settings
from io import BytesIO
from PIL import Image
import tempfile


class SiteSettingsTests(TestCase):
    def test_defaults_without_record(self):
        response = self.client.get(reverse('store:about'))
        self.assertContains(response, 'Nexa Store')
        self.assertContains(response, '--site-primary: #6750a4;')
        self.assertNotContains(response, 'rel="icon"')
        self.assertEqual(SiteSettings.objects.count(), 0)

    def test_branding_and_theme_on_all_pages(self):
        settings = SiteSettings.objects.create(name='فروشگاه دانشگاه', tagline='شعار آزمایشی',
                                               primary_color='#123456', logo='branding/logo.png',
                                               favicon='branding/favicon.png')
        product = Product.objects.create(name='نمونه', category='تست', description='تست', price=100)
        urls = ['store:about', 'store:products', 'store:contact', 'store:login', 'store:register']
        for name in urls:
            response = self.client.get(reverse(name))
            self.assertContains(response, settings.name)
            self.assertContains(response, settings.tagline)
            self.assertContains(response, '/media/branding/logo.png')
            self.assertContains(response, '/media/branding/favicon.png')
            self.assertContains(response, '--mdui-color-primary: 18,52,86;')
            self.assertContains(response, '--site-on-primary: #ffffff;')
        self.assertContains(self.client.get(reverse('store:product_detail', args=[product.pk])), settings.name)
        settings.name = 'نام جدید'
        settings.save()
        self.assertContains(self.client.get(reverse('store:products')), 'نام جدید')

    def test_blank_optional_fields(self):
        SiteSettings.objects.create(tagline='')
        response = self.client.get(reverse('store:products'))
        self.assertNotContains(response, '<span class="site-tagline">')
        self.assertNotContains(response, '<img class="site-logo"')
        self.assertNotContains(response, 'rel="icon"')

    def test_color_validation_and_contrast(self):
        for color in ['red', '#fff', '#1234567', '#12345g', '#ffffff; color:red', '#123456\n']:
            with self.assertRaises(ValidationError):
                SiteSettings(primary_color=color).full_clean()
        for color, foreground in [('#ffffff', '#000000'), ('#000000', '#ffffff'), ('#ABCDEF', '#000000')]:
            settings = SiteSettings(primary_color=color)
            settings.full_clean()
            self.assertEqual(settings.on_primary, foreground)
        self.assertEqual(SiteSettings(primary_color='#ABCDEF').primary_rgb, '171,205,239')

    def test_singleton_and_admin_permissions(self):
        settings = SiteSettings.objects.create()
        second = SiteSettings(name='نام جایگزین')
        second.save()
        self.assertEqual(second.pk, settings.pk)
        self.assertEqual(SiteSettings.objects.count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            SiteSettings.objects.bulk_create([SiteSettings(id=2)])
        user = User.objects.create_superuser(username='settings-admin', password='test-pass-123')
        request = RequestFactory().get('/admin/')
        request.user = user
        model_admin = SiteSettingsAdmin(SiteSettings, AdminSite())
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request, settings))
        self.assertEqual(SiteSettingsForm.base_fields['primary_color'].widget.input_type, 'color')

    def test_image_form_validation_and_upload(self):
        image = BytesIO()
        Image.new('RGB', (32, 32), 'purple').save(image, format='PNG')
        with tempfile.TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            form = SiteSettingsForm(
                data={'name': 'تست تصاویر', 'tagline': '', 'primary_color': '#6750a4'},
                files={'logo': SimpleUploadedFile('logo.png', image.getvalue(), content_type='image/png'),
                       'favicon': SimpleUploadedFile('icon.png', image.getvalue(), content_type='image/png')},
            )
            self.assertTrue(form.is_valid(), form.errors)
            settings = form.save()
            self.assertTrue(settings.logo.storage.exists(settings.logo.name))
            self.assertContains(self.client.get(reverse('store:about')), settings.favicon.url)
            invalid = SiteSettingsForm(data={'name': 'تست', 'primary_color': '#6750a4'},
                                       files={'logo': SimpleUploadedFile('fake.png', b'not an image')})
            self.assertFalse(invalid.is_valid())
            self.assertIn('logo', invalid.errors)


from django.test import TransactionTestCase
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


class SettingsMigrationTests(TransactionTestCase):
    def test_existing_settings_and_permissions_survive_move(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        before = [('store', '0004_sitesettings'), ('core', None)]
        try:
            executor.migrate(before)
            old_apps = executor.loader.project_state([('store', '0004_sitesettings'), ('contenttypes', '0002_remove_content_type_name'), ('auth', '0012_alter_user_first_name_max_length')]).apps
            old_settings = old_apps.get_model('store', 'SiteSettings')
            old_settings.objects.create(id=1, name='نام قبلی', tagline='شعار قبلی',
                                        primary_color='#123456', logo='branding/old.png',
                                        favicon='branding/icon.png')
            content_type = old_apps.get_model('contenttypes', 'ContentType')
            # روی نصب تازه تست، content type ممکن است قبلاً با نام core ساخته شده باشد.
            content_type.objects.filter(app_label='core', model='sitesettings').update(app_label='store')
            old_type, _ = content_type.objects.get_or_create(app_label='store', model='sitesettings')
            type_id = old_type.pk
            permission_model = old_apps.get_model('auth', 'Permission')
            permission, _ = permission_model.objects.get_or_create(
                content_type_id=type_id, codename='change_sitesettings', defaults={'name': 'Can change settings'})
            permission_id = permission.pk
            executor = MigrationExecutor(connection)
            executor.migrate(latest)
            settings = SiteSettings.objects.get(pk=1)
            self.assertEqual(settings.name, 'نام قبلی')
            self.assertEqual(settings.tagline, 'شعار قبلی')
            self.assertEqual(settings.primary_color, '#123456')
            self.assertEqual(settings.logo.name, 'branding/old.png')
            self.assertEqual(settings.favicon.name, 'branding/icon.png')
            from django.contrib.contenttypes.models import ContentType
            self.assertEqual(ContentType.objects.get(app_label='core', model='sitesettings').pk, type_id)
            self.assertFalse(ContentType.objects.filter(app_label='store', model='sitesettings').exists())
            from django.contrib.auth.models import Permission
            self.assertEqual(Permission.objects.get(pk=permission_id).content_type_id, type_id)
        finally:
            MigrationExecutor(connection).migrate(latest)
