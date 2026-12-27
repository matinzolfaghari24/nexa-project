from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.urls import reverse
from .models import Address, CartItem, Product, Order


class BuyerGatewayTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer-name')
        self.other = User.objects.create_user(username='unrelated-buyer')
        self.client.force_login(self.user)
        self.ajax = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}
        self.buyer_url = reverse('store:checkout_buyer')
        self.address = Address.objects.create(user=self.user, title='خانه', recipient='گیرنده',
            phone='09123456789', address='تهران', postal_code='1234567890')
        product = Product.objects.create(name='محصول', category='تست', description='تست', price=1000)
        CartItem.objects.create(user=self.user, product=product)

    def begin(self):
        return self.client.post(reverse('store:checkout'), {'delivery_method': 'post'}, **self.ajax)

    def create_order(self):
        self.begin()
        self.client.post(self.buyer_url, {'first_name': 'متین', 'last_name': 'نمونه'})
        self.client.post(reverse('store:checkout_address'), {'address': self.address.pk})
        preview = self.client.get(reverse('store:checkout_review'))
        self.client.post(reverse('store:checkout_review'), {'checkout': preview.context['form'].initial['checkout']})
        return Order.objects.get()

    def test_missing_names_before_address_and_saved_for_next_purchase(self):
        self.assertEqual(self.begin().json(), {'redirect': self.buyer_url})
        self.assertRedirects(self.client.get(reverse('store:checkout_address')), self.buyer_url)
        response = self.client.post(self.buyer_url, {'first_name': 'متین', 'last_name': 'نمونه'}, **self.ajax)
        self.assertEqual(response.json(), {'redirect': reverse('store:checkout_address')})
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'متین')
        self.assertEqual(self.user.last_name, 'نمونه')
        self.assertEqual(self.begin().json(), {'redirect': reverse('store:checkout_address')})
        self.assertRedirects(self.client.get(self.buyer_url), reverse('store:checkout_address'))

    def test_partial_name_preserved_and_only_missing_field_requested(self):
        self.user.first_name = 'نام قبلی'
        self.user.save()
        self.begin()
        response = self.client.get(self.buyer_url)
        self.assertTrue(response.context['form'].fields['first_name'].disabled)
        response = self.client.post(self.buyer_url, {'first_name': 'تغییر جعلی', 'last_name': 'خانوادگی', 'user': self.other.pk})
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual(self.user.first_name, 'نام قبلی')
        self.assertEqual(self.user.last_name, 'خانوادگی')
        self.assertEqual(self.other.last_name, '')

    def test_invalid_name_ajax_csrf_and_step_guards(self):
        self.assertRedirects(self.client.get(self.buyer_url), reverse('store:checkout'))
        self.begin()
        response = self.client.post(self.buyer_url, {'first_name': '  ', 'last_name': ''}, **self.ajax)
        self.assertEqual(response.status_code, 422)
        self.assertIn('first_name', response.json()['errors'])
        self.assertIn('last_name', response.json()['errors'])
        self.assertEqual(self.client.post(reverse('store:checkout_review'), {'checkout': 'bad'}, **self.ajax).json(), {'redirect': self.buyer_url})
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        self.assertEqual(strict.post(self.buyer_url, {'first_name': 'نام', 'last_name': 'نام خانوادگی'}, **self.ajax).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.buyer_url).status_code, 302)

    def test_pickup_also_collects_missing_buyer_identity(self):
        response = self.client.post(reverse('store:checkout'), {'delivery_method': 'pickup',
            'recipient': 'گیرنده حضوری', 'phone': '09123456789'}, **self.ajax)
        self.assertEqual(response.json()['redirect'], self.buyer_url)
        self.assertRedirects(self.client.post(self.buyer_url, {'first_name': 'نام', 'last_name': 'خانوادگی'}), reverse('store:checkout_review'))

    def test_buyer_snapshot_survives_account_changes(self):
        order = self.create_order()
        self.assertEqual(order.buyer_first_name, 'متین')
        self.assertEqual(order.buyer_last_name, 'نمونه')
        self.user.first_name = 'نام جدید'
        self.user.save()
        order.refresh_from_db()
        self.assertEqual(order.buyer_first_name, 'متین')
        self.assertContains(self.client.get(reverse('store:order_detail', args=[order.pk])), 'متین نمونه')

    def test_gateway_selection_required_and_invalid_value_rejected(self):
        order = self.create_order()
        url = reverse('store:payment', args=[order.pk])
        response = self.client.get(url)
        for gateway, name in Order.Gateway.choices:
            self.assertContains(response, name)
        for gateway in ['', 'unknown']:
            response = self.client.post(url, {'result': 'success', 'token': order.checkout_token, 'gateway': gateway})
            self.assertIn('gateway', response.context['form'].errors)
            order.refresh_from_db()
            self.assertFalse(order.is_paid)

    def test_gateway_recorded_for_each_retry_and_fixed_after_success(self):
        order = self.create_order()
        url = reverse('store:payment', args=[order.pk])
        for gateway in Order.Gateway.values:
            self.client.post(url, {'result': 'failed', 'token': order.checkout_token, 'gateway': gateway})
            order.refresh_from_db()
            self.assertEqual(order.payment_gateway, gateway)
            self.assertFalse(order.is_paid)
        self.client.post(url, {'result': 'success', 'token': order.checkout_token, 'gateway': 'saman'})
        order.refresh_from_db()
        self.assertTrue(order.is_paid)
        self.assertEqual(order.payment_gateway, 'saman')
        self.client.post(url, {'result': 'success', 'token': order.checkout_token, 'gateway': 'mellat'})
        order.refresh_from_db()
        self.assertEqual(order.payment_gateway, 'saman')
