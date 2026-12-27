from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.urls import reverse
from .forms import AddressForm
from .models import Address, Product, CartItem, Order


class CheckoutFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='flow-buyer', first_name='نام', last_name='خریدار')
        self.other = User.objects.create_user(username='other-flow-buyer')
        self.client.force_login(self.user)
        self.product = Product.objects.create(name='کالای نمونه', category='تست', description='تست', price=1000)
        CartItem.objects.create(user=self.user, product=self.product, quantity=2)
        self.data = {'title': 'خانه', 'recipient': 'گیرنده', 'phone': '09123456789',
                     'address': 'تهران، خیابان نمونه', 'postal_code': '1234567890'}
        self.address = Address.objects.create(user=self.user, **self.data)
        self.other_address = Address.objects.create(user=self.other, **{**self.data, 'title': 'آدرس خصوصی'})

    def start_shipping(self, method='post'):
        self.assertRedirects(self.client.post(reverse('store:checkout'), {'delivery_method': method}), reverse('store:checkout_address'))
        self.assertRedirects(self.client.post(reverse('store:checkout_address'), {'address': self.address.pk}), reverse('store:checkout_review'))

    def submit_preview(self):
        response = self.client.get(reverse('store:checkout_review'))
        self.assertEqual(response.status_code, 200)
        token = response.context['form'].initial['checkout']
        return self.client.post(reverse('store:checkout_review'), {'checkout': token})

    def test_shipping_success_payment_and_return_to_order(self):
        self.start_shipping()
        response = self.submit_preview()
        order = Order.objects.get()
        self.assertRedirects(response, reverse('store:payment', args=[order.pk]))
        self.assertEqual(order.address, self.address.address)
        self.assertEqual(order.delivery_method, 'post')
        self.assertEqual(order.total_price, 2000)
        self.assertFalse(order.is_paid)
        payment_url = response.url
        self.assertContains(self.client.get(payment_url), 'هیچ شماره کارت')
        response = self.client.post(payment_url, {'gateway': 'mellat', 'result': 'success', 'token': order.checkout_token})
        self.assertRedirects(response, reverse('store:order_detail', args=[order.pk]))
        order.refresh_from_db()
        self.assertTrue(order.is_paid)
        self.assertTrue(order.payment_is_demo)
        self.assertEqual(order.status, Order.Status.REGISTERED)
        self.assertContains(self.client.get(response.url), 'وجه واقعی دریافت نشده')
        paid_at = order.paid_at
        self.client.post(payment_url, {'gateway': 'mellat', 'result': 'success', 'token': order.checkout_token})
        order.refresh_from_db()
        self.assertEqual(order.paid_at, paid_at)

    def test_pickup_skips_address_and_requires_contact(self):
        response = self.client.post(reverse('store:checkout'), {'delivery_method': 'pickup'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        response = self.client.post(reverse('store:checkout'), {
            'delivery_method': 'pickup', 'recipient': 'تحویل حضوری', 'phone': '09123456789'})
        self.assertRedirects(response, reverse('store:checkout_review'))
        self.submit_preview()
        order = Order.objects.get()
        self.assertEqual(order.delivery_method, 'pickup')
        self.assertEqual(order.postal_code, '')
        self.assertEqual(order.recipient, 'تحویل حضوری')

    def test_steps_cannot_be_skipped(self):
        self.assertRedirects(self.client.get(reverse('store:checkout_review')), reverse('store:checkout'))
        self.assertRedirects(self.client.get(reverse('store:checkout_address')), reverse('store:checkout'))
        self.client.post(reverse('store:checkout'), {'delivery_method': 'post'})
        self.assertRedirects(self.client.get(reverse('store:checkout_review')), reverse('store:checkout_address'))
        self.client.post(reverse('store:checkout_address'), {'address': self.other_address.pk})
        self.assertFalse(Order.objects.exists())

    def test_multiple_addresses_edit_delete_and_owner_protection(self):
        response = self.client.post(reverse('store:addresses'), {**self.data, 'title': 'محل کار', 'user': self.other.pk})
        self.assertRedirects(response, reverse('store:addresses'))
        self.assertEqual(Address.objects.filter(user=self.user).count(), 2)
        self.assertNotContains(self.client.get(reverse('store:addresses')), 'آدرس خصوصی')
        self.assertEqual(self.client.get(reverse('store:edit_address', args=[self.other_address.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('store:edit_address', args=[self.other_address.pk]), self.data).status_code, 404)
        self.assertEqual(self.client.post(reverse('store:delete_address', args=[self.other_address.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('store:delete_address', args=[self.address.pk])).status_code, 405)
        self.client.post(reverse('store:edit_address', args=[self.address.pk]), {**self.data, 'title': 'خانه جدید'})
        self.address.refresh_from_db()
        self.assertEqual(self.address.title, 'خانه جدید')
        self.client.post(reverse('store:delete_address', args=[self.address.pk]))
        self.assertFalse(Address.objects.filter(pk=self.address.pk).exists())

    def test_invalid_address_and_delivery(self):
        for changes in [{'phone': '123'}, {'postal_code': 'abc'}, {'address': ''}, {'recipient': ''}]:
            self.assertFalse(AddressForm(data={**self.data, **changes}).is_valid())
        response = self.client.post(reverse('store:checkout'), {'delivery_method': 'invalid'})
        self.assertTrue(response.context['form'].errors)

    def test_changed_or_deleted_address_requires_new_preview(self):
        self.start_shipping()
        token = self.client.get(reverse('store:checkout_review')).context['form'].initial['checkout']
        self.address.address = 'آدرس تغییرکرده'
        self.address.save()
        response = self.client.post(reverse('store:checkout_review'), {'checkout': token})
        self.assertContains(response, 'آدرس تغییر کرده')
        self.assertFalse(Order.objects.exists())
        self.address.delete()
        self.assertRedirects(self.client.get(reverse('store:checkout_review')), reverse('store:checkout_address'))
        self.assertTrue(CartItem.objects.filter(user=self.user).exists())

    def test_order_snapshot_survives_address_deletion(self):
        self.start_shipping('courier')
        self.submit_preview()
        order = Order.objects.get()
        address = order.address
        self.address.delete()
        order.refresh_from_db()
        self.assertEqual(order.delivery_method, 'courier')
        self.assertEqual(order.address, address)

    def test_failed_cancelled_and_retried_payment(self):
        self.start_shipping()
        self.submit_preview()
        order = Order.objects.get()
        url = reverse('store:payment', args=[order.pk])
        for result in ['failed', 'cancel']:
            self.assertRedirects(self.client.post(url, {'gateway': 'mellat', 'result': result, 'token': order.checkout_token}), reverse('store:order_detail', args=[order.pk]))
            order.refresh_from_db()
            self.assertFalse(order.is_paid)
            self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {'gateway': 'mellat', 'result': 'success', 'token': order.checkout_token})
        order.refresh_from_db()
        self.assertTrue(order.payment_is_demo)

    def test_payment_ownership_csrf_token_and_no_get_mutation(self):
        self.start_shipping()
        self.submit_preview()
        order = Order.objects.get()
        url = reverse('store:payment', args=[order.pk])
        self.client.get(url)
        order.refresh_from_db()
        self.assertFalse(order.is_paid)
        response = self.client.post(url, {'gateway': 'mellat', 'result': 'success', 'token': '00000000-0000-0000-0000-000000000001'})
        self.assertTrue(response.context['form'].errors)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        self.assertEqual(strict.post(url, {'gateway': 'mellat', 'result': 'success', 'token': order.checkout_token}).status_code, 403)
        self.assertEqual(strict.post(reverse('store:addresses'), self.data).status_code, 403)
        self.assertEqual(strict.post(reverse('store:delete_address', args=[self.address.pk])).status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {'gateway': 'mellat', 'result': 'success', 'token': order.checkout_token}).status_code, 404)
        order.refresh_from_db()
        self.assertFalse(order.is_paid)

    def test_cancelled_order_cannot_be_paid(self):
        self.start_shipping()
        self.submit_preview()
        order = Order.objects.get()
        order.status = Order.Status.CANCELLED
        order.save()
        self.client.post(reverse('store:payment', args=[order.pk]), {'gateway': 'mellat', 'result': 'success', 'token': order.checkout_token})
        order.refresh_from_db()
        self.assertFalse(order.is_paid)

    def test_new_routes_require_login(self):
        self.client.logout()
        for name in ['checkout', 'checkout_address', 'checkout_review', 'addresses']:
            self.assertEqual(self.client.get(reverse('store:' + name)).status_code, 302)

    def test_missing_delivery_signature_cannot_bypass_steps(self):
        from .orders import checkout_signature
        items = list(CartItem.objects.filter(user=self.user).select_related('product'))
        token = checkout_signature(self.user, items)
        response = self.client.post(reverse('store:checkout_review'), {'checkout': token})
        self.assertContains(response, 'ابتدا روش دریافت و آدرس')
        self.assertFalse(Order.objects.exists())

    def test_payment_with_valid_csrf_and_invalid_result(self):
        self.start_shipping()
        self.submit_preview()
        order = Order.objects.get()
        url = reverse('store:payment', args=[order.pk])
        response = self.client.post(url, {'result': 'invalid', 'token': order.checkout_token})
        self.assertIn('result', response.context['form'].errors)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        strict.get(url)
        token = strict.cookies['csrftoken'].value
        self.assertRedirects(strict.post(url, {'gateway': 'mellat', 'result': 'success', 'token': order.checkout_token,
                                             'csrfmiddlewaretoken': token}), reverse('store:order_detail', args=[order.pk]))
        order.refresh_from_db()
        self.assertTrue(order.payment_is_demo)
