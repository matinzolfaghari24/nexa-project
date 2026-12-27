from unittest.mock import patch
from django.contrib.auth.models import User
from django.contrib.admin.sites import AdminSite
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, Client, RequestFactory
from django.urls import reverse
from .admin import OrderAdmin
from .models import Product, CartItem, Order, OrderDetail, Address
from .orders import checkout_signature, place_order, address_snapshot


class OrderTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer', first_name='نام', last_name='خریدار')
        self.other = User.objects.create_user(username='other-buyer')
        self.product = Product.objects.create(name='محصول سفارش', category='تست', description='تست', price=1000)
        self.item = CartItem.objects.create(user=self.user, product=self.product, quantity=3)
        self.client.force_login(self.user)
        self.checkout_url = reverse('store:checkout_review')
        self.address = Address.objects.create(user=self.user, title='خانه', recipient='خریدار نمونه',
            phone='09123456789', postal_code='1234567890', address='تهران، آدرس آزمایشی')
        session = self.client.session
        session['checkout_draft'] = {'delivery_method': 'post', 'address_id': self.address.pk}
        session.save()
        self.data = {'recipient': 'خریدار نمونه', 'phone': '09123456789', 'postal_code': '1234567890',
                     'address': 'تهران، آدرس آزمایشی', 'checkout': checkout_signature(self.user, [self.item], address_snapshot(self.address, 'post'))}

    def test_checkout_preview_and_order_creation(self):
        response = self.client.get(self.checkout_url)
        self.assertContains(response, 'پیش‌فاکتور')
        self.assertEqual(response.context['total'], 3000)
        self.assertFalse(Order.objects.exists())
        self.data['checkout'] = response.context['form'].initial['checkout']
        response = self.client.post(self.checkout_url, self.data)
        order = Order.objects.get()
        self.assertRedirects(response, reverse('store:payment', args=[order.pk]))
        detail = order.details.get()
        self.assertEqual(detail.product_id, self.product.pk)
        self.assertEqual(detail.quantity, 3)
        self.assertEqual(detail.price, 1000)
        self.assertEqual(order.total_price, 3000)
        self.assertFalse(order.is_paid)
        self.assertIsNotNone(order.created_at)
        self.assertFalse(CartItem.objects.filter(user=self.user).exists())
        self.assertContains(self.client.get(reverse('store:order_detail', args=[order.pk])), 'پیش‌فاکتور سفارش')

    def test_duplicate_submission_does_not_duplicate_or_clear_new_cart(self):
        first = self.client.post(self.checkout_url, self.data)
        CartItem.objects.create(user=self.user, product=self.product, quantity=1)
        second = self.client.post(self.checkout_url, self.data)
        self.assertEqual(first.url, second.url)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(CartItem.objects.get(user=self.user).quantity, 1)

    def test_snapshot_survives_product_edit_and_deletion(self):
        order = place_order(self.user, self.data)
        self.product.name = 'نام جدید'
        self.product.price = 99999
        self.product.save()
        self.assertEqual(order.total_price, 3000)
        self.product.delete()
        detail = order.details.get()
        self.assertIsNone(detail.product)
        self.assertEqual(detail.product_name, 'محصول سفارش')
        self.assertEqual(detail.total_price, 3000)

    def test_empty_unavailable_and_changed_cart_rejected(self):
        self.product.is_available = False
        self.product.save()
        response = self.client.post(self.checkout_url, self.data)
        self.assertContains(response, 'ناموجود')
        self.assertFalse(Order.objects.exists())
        self.product.is_available = True
        self.product.price = 2000
        self.product.save()
        response = self.client.post(self.checkout_url, self.data)
        self.assertContains(response, 'تغییر کرده')
        self.assertTrue(CartItem.objects.filter(user=self.user).exists())
        self.item.delete()
        response = self.client.post(self.checkout_url, self.data)
        self.assertContains(response, 'سبد خرید شما خالی است.')
        self.assertFalse(Order.objects.exists())

    def test_rollback_preserves_cart(self):
        with patch('store.orders.OrderDetail.objects.bulk_create', side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                place_order(self.user, self.data)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(CartItem.objects.filter(pk=self.item.pk).exists())

    def test_login_and_owner_access(self):
        order = place_order(self.user, self.data)
        detail_url = reverse('store:order_detail', args=[order.pk])
        self.client.logout()
        for url in [self.checkout_url, reverse('store:orders'), detail_url]:
            self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(self.client.post(self.checkout_url, self.data).status_code, 302)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertNotContains(self.client.get(reverse('store:orders')), self.data['recipient'])
        with self.assertRaises(ValidationError):
            place_order(self.other, self.data)

    def test_validation_and_tampered_signature(self):
        for changes in [{'checkout': ''}, {'checkout': 'tampered'}]:
            response = self.client.post(self.checkout_url, {**self.data, **changes})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context['form'].errors)
            self.assertFalse(Order.objects.exists())

    def test_posted_price_owner_and_payment_fields_ignored(self):
        response = self.client.post(self.checkout_url, {**self.data, 'price': 1, 'quantity': 1,
                                                       'user': self.other.pk, 'paid_at': '2026-01-01'})
        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total_price, 3000)
        self.assertFalse(order.is_paid)

    def test_csrf_and_method_protection(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.checkout_url, self.data).status_code, 403)
        self.assertEqual(self.client.delete(self.checkout_url).status_code, 405)
        self.assertFalse(Order.objects.exists())
        client.get(reverse('store:checkout'))
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.checkout_url, {**self.data, 'csrfmiddlewaretoken': token}).status_code, 302)

    def test_payment_confirmation_changes_invoice_and_preserves_time(self):
        order = place_order(self.user, self.data)
        request = RequestFactory().post('/admin/')
        request.user = User.objects.create_superuser(username='order-admin', password='test-pass-123')
        request.session = {}
        request._messages = FallbackStorage(request)
        model_admin = OrderAdmin(Order, AdminSite())
        model_admin.confirm_payment(request, Order.objects.filter(pk=order.pk))
        order.refresh_from_db()
        paid_at = order.paid_at
        self.assertTrue(order.is_paid)
        self.assertContains(self.client.get(reverse('store:order_detail', args=[order.pk])), 'فاکتور سفارش')
        self.assertNotContains(self.client.get(reverse('store:order_detail', args=[order.pk])), 'پیش‌فاکتور سفارش')
        model_admin.confirm_payment(request, Order.objects.filter(pk=order.pk))
        order.refresh_from_db()
        self.assertEqual(order.paid_at, paid_at)
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request, order))

    def test_positive_quantity_constraint(self):
        order = place_order(self.user, self.data)
        with self.assertRaises(IntegrityError), transaction.atomic():
            order.details.update(quantity=0)

    def test_expired_preview_rejected(self):
        from django.core import signing
        with patch('store.orders.signing.loads', side_effect=signing.SignatureExpired('expired')):
            with self.assertRaisesMessage(ValidationError, 'منقضی'):
                place_order(self.user, self.data)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(CartItem.objects.filter(pk=self.item.pk).exists())

    def test_non_staff_cannot_confirm_payment_in_admin(self):
        order = place_order(self.user, self.data)
        response = self.client.post(reverse('admin:store_order_changelist'), {
            'action': 'confirm_payment', '_selected_action': [order.pk],
        })
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertFalse(order.is_paid)
