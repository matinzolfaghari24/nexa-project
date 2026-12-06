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
