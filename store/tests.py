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
