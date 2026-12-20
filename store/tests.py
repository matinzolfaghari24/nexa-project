from django.test import TestCase
from django.urls import reverse
from .models import Product


class ProductTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name='محصول آزمایشی', category='لپ‌تاپ',
            description='توضیح کامل محصول', price=100000, is_available=False,
        )

    def test_product_list(self):
        response = self.client.get(reverse('store:products'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.product.name)
        self.assertContains(response, 'ناموجود')
        self.assertContains(response, 'images/no-image.png')

    def test_product_detail(self):
        response = self.client.get(reverse('store:product_detail', args=[self.product.pk]))
        self.assertContains(response, self.product.description)
        self.assertContains(response, str(self.product.price))

    def test_missing_product(self):
        response = self.client.get(reverse('store:product_detail', args=[999]))
        self.assertEqual(response.status_code, 404)

    def test_empty_list(self):
        Product.objects.all().delete()
        response = self.client.get(reverse('store:products'))
        self.assertContains(response, 'هنوز محصولی اضافه نشده است.')

    def test_product_image(self):
        self.product.image = 'products/example.png'
        self.product.save()
        for url in [reverse('store:products'), reverse('store:product_detail', args=[self.product.pk])]:
            self.assertContains(self.client.get(url), '/media/products/example.png')


from django.contrib.auth.models import User
from django.test import Client
from .models import CartItem


class CartTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student', password='test-pass-123')
        self.other = User.objects.create_user(username='other', password='test-pass-123')
        self.product = Product.objects.create(name='کالای تست', category='موبایل', description='تست', price=120)
        self.add_url = reverse('store:add_to_cart', args=[self.product.pk])
        self.cart_url = reverse('store:cart')

    def test_anonymous_cannot_add_or_view(self):
        self.assertRedirects(self.client.get(self.cart_url), reverse('store:login') + '?next=/cart/')
        response = self.client.post(self.add_url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('store:login') + '?next='))
        self.assertFalse(CartItem.objects.exists())

    def test_add_repeat_and_display(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(self.add_url), self.cart_url)
        self.client.post(self.add_url)
        item = CartItem.objects.get(user=self.user)
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.total_price, 240)
        response = self.client.get(self.cart_url)
        self.assertContains(response, self.product.name)
        self.assertEqual(response.context['total'], 240)
        self.assertEqual(CartItem.objects.count(), 1)

    def test_user_isolation_and_remove(self):
        other_item = CartItem.objects.create(user=self.other, product=self.product)
        self.client.force_login(self.user)
        response = self.client.get(self.cart_url)
        self.assertEqual(list(response.context['items']), [])
        remove_url = reverse('store:remove_from_cart', args=[other_item.pk])
        self.assertEqual(self.client.post(remove_url).status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=other_item.pk).exists())
        self.client.post(self.add_url)
        own = CartItem.objects.get(user=self.user)
        self.assertRedirects(self.client.post(reverse('store:remove_from_cart', args=[own.pk])), self.cart_url)
        self.assertContains(self.client.get(self.cart_url), 'سبد خرید شما خالی است.')

    def test_unavailable_and_missing_product(self):
        self.client.force_login(self.user)
        self.product.is_available = False
        self.product.save()
        self.client.post(self.add_url)
        self.assertFalse(CartItem.objects.exists())
        self.assertEqual(self.client.post(reverse('store:add_to_cart', args=[999])).status_code, 404)

    def test_get_cannot_change_cart(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.add_url).status_code, 405)
        item = CartItem.objects.create(user=self.user, product=self.product)
        self.assertEqual(self.client.get(reverse('store:remove_from_cart', args=[item.pk])).status_code, 405)
        self.assertTrue(CartItem.objects.filter(pk=item.pk).exists())

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.add_url).status_code, 403)
        self.assertFalse(CartItem.objects.exists())

    def test_login_return_and_external_redirect_rejected(self):
        login_url = reverse('store:login')
        credentials = {'username': 'student', 'password': 'test-pass-123'}
        self.assertRedirects(self.client.post(login_url + '?next=/cart/', credentials), self.cart_url)
        self.client.logout()
        self.assertRedirects(self.client.post(login_url + '?next=https://example.com/', credentials), reverse('store:about'))

    def test_buttons_and_full_guest_login_flow(self):
        detail = reverse('store:product_detail', args=[self.product.pk])
        self.assertContains(self.client.get(detail), 'برای افزودن به سبد خرید وارد شوید')
        login_redirect = self.client.post(self.add_url).url
        self.assertRedirects(self.client.post(login_redirect, {'username': 'student', 'password': 'test-pass-123'}), detail)
        self.assertContains(self.client.get(detail), 'افزودن به سبد خرید')
        self.assertContains(self.client.get(reverse('store:products')), 'افزودن به سبد خرید')
        self.assertRedirects(self.client.post(self.add_url), self.cart_url)
        self.client.logout()
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.cart_url), self.product.name)


class LogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='logout-student', password='test-pass-123')
        self.client.force_login(self.user)
        self.url = reverse('store:logout')

    def test_logout_clears_session_and_protects_cart(self):
        product = Product.objects.create(name='محصول سبد', category='موبایل', description='تست', price=100)
        CartItem.objects.create(user=self.user, product=product)
        response = self.client.post(self.url, follow=True)
        self.assertRedirects(response, reverse('store:about'))
        self.assertContains(response, 'با موفقیت از حساب کاربری خارج شدید.')
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.get(reverse('store:cart')).status_code, 302)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.assertTrue(CartItem.objects.filter(user=self.user).exists())

    def test_get_does_not_logout(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_csrf_required_and_valid_submission(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url).status_code, 403)
        self.assertIn('_auth_user_id', client.session)
        client.get(reverse('store:about'))
        token = client.cookies['csrftoken'].value
        self.assertRedirects(client.post(self.url, {'csrfmiddlewaretoken': token}), reverse('store:about'))
        self.assertNotIn('_auth_user_id', client.session)

    def test_menu_changes_after_logout(self):
        response = self.client.get(reverse('store:about'))
        self.assertContains(response, 'action="' + self.url + '"')
        self.client.post(self.url)
        response = self.client.get(reverse('store:about'))
        self.assertNotContains(response, 'action="' + self.url + '"')
        self.assertContains(response, 'href="' + reverse('store:login') + '"')


from .models import ProductLike
from django.db import IntegrityError, transaction
from store.admin import ProductAdmin
from django.contrib.admin.sites import AdminSite


class LikeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='fan', password='test-pass-123')
        self.other = User.objects.create_user(username='other-fan', password='test-pass-123')
        self.product = Product.objects.create(name='محصول محبوب', category='موبایل', description='تست', price=100)
        self.like_url = reverse('store:like_product', args=[self.product.pk])
        self.unlike_url = reverse('store:unlike_product', args=[self.product.pk])
        self.favorites_url = reverse('store:favorites')

    def test_login_required(self):
        for url in [self.like_url, self.unlike_url]:
            self.assertEqual(self.client.post(url).status_code, 302)
        self.assertRedirects(self.client.get(self.favorites_url), reverse('store:login') + '?next=/favorites/')
        self.assertFalse(ProductLike.objects.exists())

    def test_like_repeat_count_and_unlike(self):
        self.client.force_login(self.user)
        self.client.post(self.like_url)
        self.client.post(self.like_url)
        self.assertEqual(self.product.like_count, 1)
        self.assertContains(self.client.get(self.favorites_url), self.product.name)
        response = self.client.get(reverse('store:product_detail', args=[self.product.pk]))
        self.assertContains(response, 'لغو پسندیدن')
        self.assertContains(response, 'تعداد لایک: 1')
        self.assertRedirects(self.client.post(self.unlike_url), self.favorites_url)
        self.client.post(self.unlike_url)
        self.assertEqual(self.product.like_count, 0)
        self.assertContains(self.client.get(self.favorites_url), 'هنوز محصولی را نپسندیده‌اید.')

    def test_users_are_isolated_and_count_is_shared(self):
        ProductLike.objects.create(user=self.other, product=self.product)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get(self.favorites_url), self.product.name)
        self.client.post(self.like_url)
        self.assertEqual(self.product.like_count, 2)
        self.assertEqual(ProductAdmin(Product, AdminSite()).likes_total(self.product), 2)
        self.client.post(self.unlike_url)
        self.assertTrue(ProductLike.objects.filter(user=self.other, product=self.product).exists())
        self.assertEqual(self.product.like_count, 1)

    def test_post_and_csrf_required(self):
        self.client.force_login(self.user)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        for url in [self.like_url, self.unlike_url]:
            self.assertEqual(self.client.get(url).status_code, 405)
            self.assertEqual(client.post(url).status_code, 403)
        client.get(reverse('store:product_detail', args=[self.product.pk]))
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.like_url, {'csrfmiddlewaretoken': token}).status_code, 302)
        self.assertEqual(self.product.like_count, 1)

    def test_missing_product_and_database_uniqueness(self):
        self.client.force_login(self.user)
        for name in ['like_product', 'unlike_product']:
            self.assertEqual(self.client.post(reverse('store:' + name, args=[999])).status_code, 404)
        ProductLike.objects.create(user=self.user, product=self.product)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductLike.objects.create(user=self.user, product=self.product)

    def test_guest_and_authenticated_buttons(self):
        url = reverse('store:products')
        self.assertContains(self.client.get(url), 'برای پسندیدن وارد شوید')
        self.client.force_login(self.user)
        self.assertContains(self.client.get(url), '♡ پسندیدن')
        self.client.post(self.like_url)
        self.assertContains(self.client.get(url), '♥ لغو پسندیدن')


class AjaxLikeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ajax-fan')
        self.product = Product.objects.create(name='تست AJAX', category='تست', description='تست', price=100)
        self.like_url = reverse('store:like_product', args=[self.product.pk])
        self.unlike_url = reverse('store:unlike_product', args=[self.product.pk])
        self.headers = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}

    def test_json_without_redirect_and_repeat_safety(self):
        self.client.force_login(self.user)
        for _ in range(2):
            response = self.client.post(self.like_url, **self.headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {'liked': True, 'count': 1})
            self.assertNotIn('Location', response.headers)
        for _ in range(2):
            response = self.client.post(self.unlike_url, **self.headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {'liked': False, 'count': 0})
        self.assertFalse(ProductLike.objects.exists())

    def test_expired_login_returns_401_without_redirect(self):
        for url in [self.like_url, self.unlike_url]:
            response = self.client.post(url, **self.headers)
            self.assertEqual(response.status_code, 401)
            self.assertIn('error', response.json())
            self.assertNotIn('Location', response.headers)
        self.assertFalse(ProductLike.objects.exists())

    def test_ajax_csrf_and_get_protection(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        for url in [self.like_url, self.unlike_url]:
            self.assertEqual(client.post(url, **self.headers).status_code, 403)
            self.assertEqual(client.get(url, **self.headers).status_code, 405)
        client.get(reverse('store:products'))
        token = client.cookies['csrftoken'].value
        response = client.post(self.like_url, {'csrfmiddlewaretoken': token}, **self.headers)
        self.assertEqual(response.json(), {'liked': True, 'count': 1})

    def test_ajax_shared_count_and_private_favorites(self):
        other = User.objects.create_user(username='second-ajax-fan')
        ProductLike.objects.create(user=other, product=self.product)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.like_url, **self.headers).json()['count'], 2)
        response = self.client.get(reverse('store:favorites'))
        self.assertContains(response, 'data-favorites')
        self.assertContains(response, 'js/likes.js')
        self.assertContains(response, 'like-form')
        self.assertEqual(self.client.post(self.unlike_url, **self.headers).json()['count'], 1)
        self.assertTrue(ProductLike.objects.filter(user=other).exists())


from .models import SiteSettings
from store.admin import SiteSettingsAdmin, SiteSettingsForm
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
