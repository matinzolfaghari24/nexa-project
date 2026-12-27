from django.contrib.auth.models import User, Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from .models import Order


class OrderStatusTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='status-owner')
        self.admin = User.objects.create_superuser(username='status-admin', password='test-pass-123')
        self.order = Order.objects.create(user=self.user, recipient='گیرنده', phone='09123456789',
                                          postal_code='1234567890', address='تهران')
        self.change_url = reverse('admin:store_order_change', args=[self.order.pk])

    def test_default_and_customer_display(self):
        self.assertEqual(self.order.status, Order.Status.REGISTERED)
        self.client.force_login(self.user)
        self.order.status = Order.Status.SHIPPED
        self.order.save()
        for url in [reverse('store:orders'), reverse('store:order_detail', args=[self.order.pk])]:
            self.assertContains(self.client.get(url), 'ارسال‌شده')

    def test_admin_can_edit_each_status_without_marking_paid(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.change_url)
        self.assertIn('status', response.context['adminform'].form.fields)
        for status in Order.Status.values:
            response = self.client.post(self.change_url, {'status': status, '_save': 'Save',
                'details-TOTAL_FORMS': '0', 'details-INITIAL_FORMS': '0',
                'details-MIN_NUM_FORMS': '0', 'details-MAX_NUM_FORMS': '1000'})
            self.assertEqual(response.status_code, 302)
            self.order.refresh_from_db()
            self.assertEqual(self.order.status, status)
            self.assertFalse(self.order.is_paid)

    def test_invalid_status_rejected_in_admin_and_database(self):
        self.client.force_login(self.admin)
        response = self.client.post(self.change_url, {'status': 'invalid',
            'details-TOTAL_FORMS': '0', 'details-INITIAL_FORMS': '0',
            'details-MIN_NUM_FORMS': '0', 'details-MAX_NUM_FORMS': '1000'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('status', response.context['adminform'].form.errors)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Order.objects.filter(pk=self.order.pk).update(status='invalid')

    def test_customer_and_view_only_staff_cannot_edit_status(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.change_url, {'status': 'delivered'}).status_code, 302)
        staff = User.objects.create_user(username='viewer', is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename='view_order'))
        self.client.force_login(staff)
        self.assertEqual(self.client.post(self.change_url, {'status': 'delivered'}).status_code, 403)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.REGISTERED)
