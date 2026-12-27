from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.urls import reverse
from .models import Product, CartItem, Order, Address
from .orders import checkout_signature, address_snapshot


class ShopUXTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ux-user', first_name='نام', last_name='خریدار')
        self.other = User.objects.create_user(username='ux-other')
        self.client.force_login(self.user)
        self.product = Product.objects.create(name='محصول', category='تست', description='تست', price=1000)
        self.item = CartItem.objects.create(user=self.user, product=self.product, quantity=2)
        self.url = reverse('store:update_cart_quantity', args=[self.item.pk])
        self.ajax = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}
        self.address = Address.objects.create(user=self.user, title='خانه', recipient='گیرنده',
            phone='09123456789', address='تهران', postal_code='1234567890')

    def test_quantity_updates_totals_without_redirect(self):
        response = self.client.post(self.url, {'quantity': 3}, **self.ajax)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'quantity': 3, 'line_total': 3000, 'total': 3000, 'count': 1})
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 3)
        self.assertNotIn('Location', response.headers)

    def test_invalid_quantities_and_unavailable_product(self):
        for value in ['0', '-1', '100', '1.5', 'bad', '', '999999999999999999999']:
            response = self.client.post(self.url, {'quantity': value}, **self.ajax)
            self.assertEqual(response.status_code, 422)
            self.item.refresh_from_db()
            self.assertEqual(self.item.quantity, 2)
        self.product.is_available = False
        self.product.save()
        self.assertEqual(self.client.post(self.url, {'quantity': 3}, **self.ajax).status_code, 422)

    def test_quantity_owner_login_csrf_and_get(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        self.assertEqual(strict.post(self.url, {'quantity': 3}, **self.ajax).status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.url, {'quantity': 3}, **self.ajax).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.post(self.url, {'quantity': 3}, **self.ajax).status_code, 302)

    def test_regular_quantity_post_and_cart_ui(self):
        self.assertRedirects(self.client.post(self.url, {'quantity': 4}), reverse('store:cart'))
        response = self.client.get(reverse('store:cart'))
        self.assertContains(response, 'data-quantity-form')
        self.assertContains(response, 'data-cart-total')
        self.assertContains(response, 'js/shop-ux.js')

    def test_add_and_remove_without_redirect(self):
        add = reverse('store:add_to_cart', args=[self.product.pk])
        self.assertEqual(self.client.post(add, **self.ajax).status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 3)
        response = self.client.post(reverse('store:remove_from_cart', args=[self.item.pk]), **self.ajax)
        self.assertEqual(response.json(), {'count': 0, 'total': 0})

    def test_add_quantity_cap_and_unavailable(self):
        add = reverse('store:add_to_cart', args=[self.product.pk])
        self.item.quantity = 99
        self.item.save()
        self.assertEqual(self.client.post(add, **self.ajax).status_code, 422)
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 99)
        self.product.is_available = False
        self.product.save()
        self.assertEqual(self.client.post(add, **self.ajax).status_code, 422)
        self.client.logout()
        self.assertEqual(self.client.post(add, **self.ajax).status_code, 401)

    def test_delivery_ajax_validation_and_conditional_fields(self):
        url = reverse('store:checkout')
        response = self.client.post(url, {'delivery_method': 'pickup'}, **self.ajax)
        self.assertEqual(response.status_code, 422)
        self.assertIn('recipient', response.json()['errors'])
        self.assertIn('phone', response.json()['errors'])
        response = self.client.post(url, {'delivery_method': 'pickup', 'recipient': 'گیرنده', 'phone': '09123456789'}, **self.ajax)
        self.assertEqual(response.json(), {'redirect': reverse('store:checkout_review')})
        response = self.client.post(url, {'delivery_method': 'post', 'phone': 'invalid'}, **self.ajax)
        self.assertEqual(response.json(), {'redirect': reverse('store:checkout_address')})
        self.assertFalse(self.client.session['checkout_draft']['phone'])

    def test_address_ajax_validation_and_next_step(self):
        self.client.post(reverse('store:checkout'), {'delivery_method': 'post'})
        url = reverse('store:checkout_address')
        response = self.client.post(url, {'address': ''}, **self.ajax)
        self.assertEqual(response.status_code, 422)
        self.assertIn('address', response.json()['errors'])
        response = self.client.post(url, {'address': self.address.pk}, **self.ajax)
        self.assertEqual(response.json(), {'redirect': reverse('store:checkout_review')})

    def test_review_ajax_and_order_rows(self):
        response = self.client.post(reverse('store:checkout_review'), {'checkout': 'invalid'}, **self.ajax)
        self.assertEqual(response.status_code, 422)
        token = checkout_signature(self.user, [self.item], address_snapshot(self.address, 'post'))
        response = self.client.post(reverse('store:checkout_review'), {'checkout': token}, **self.ajax)
        order = Order.objects.get()
        self.assertEqual(response.json(), {'redirect': reverse('store:payment', args=[order.pk])})
        self.assertContains(self.client.get(reverse('store:orders')), 'order-list-table')
        detail = self.client.get(reverse('store:order_detail', args=[order.pk]))
        self.assertContains(detail, '<table')
        self.assertContains(detail, self.product.name)

    def test_review_has_no_extra_demo_message_and_payment_title(self):
        self.client.post(reverse('store:checkout'), {'delivery_method': 'post'})
        self.client.post(reverse('store:checkout_address'), {'address': self.address.pk})
        response = self.client.get(reverse('store:checkout_review'))
        self.assertNotContains(response, 'شبیه‌سازی')
        self.assertNotContains(response, 'هزینه ارسال در این نسخه')
        token = response.context['form'].initial['checkout']
        self.client.post(reverse('store:checkout_review'), {'checkout': token})
        order = Order.objects.get()
        response = self.client.get(reverse('store:payment', args=[order.pk]))
        self.assertContains(response, '<h1>درگاه پرداخت</h1>', html=True)
        self.assertContains(response, 'این پرداخت شبیه‌سازی است')

    def test_quantity_change_invalidates_previous_invoice(self):
        token = checkout_signature(self.user, [self.item], address_snapshot(self.address, 'post'))
        self.client.post(self.url, {'quantity': 5}, **self.ajax)
        response = self.client.post(reverse('store:checkout_review'), {'checkout': token}, **self.ajax)
        self.assertEqual(response.status_code, 422)
        self.assertIn('__all__', response.json()['errors'])
        self.assertFalse(Order.objects.exists())

    def test_invalid_ajax_submission_does_not_change_saved_delivery(self):
        self.client.post(reverse('store:checkout'), {'delivery_method': 'post'}, **self.ajax)
        before = self.client.session['checkout_draft']
        response = self.client.post(reverse('store:checkout'), {'delivery_method': 'pickup', 'phone': 'bad'}, **self.ajax)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.session['checkout_draft'], before)
