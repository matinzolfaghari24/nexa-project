from django.test import TestCase
from django.urls import reverse
from .models import Product


class ProductSearchTests(TestCase):
    def setUp(self):
        self.url = reverse('store:product_search')
        self.product = Product.objects.create(name='لپ‌تاپ دانشجویی', category='کامپیوتر',
                                              description='توضیح جداگانه', price=120000)

    def test_search_name_and_category_for_guest(self):
        for query in ['دانشجویی', 'کامپیوتر', '  دانشجویی  ']:
            response = self.client.get(self.url, {'q': query})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['results'], [{
                'name': self.product.name, 'price': 120000,
                'image': '/static/images/no-image.png',
                'url': reverse('store:product_detail', args=[self.product.pk]),
            }])

    def test_empty_short_and_no_match(self):
        for query in ['', ' ', 'ل', 'محصول ناشناخته', 'توضیح جداگانه', "' OR 1=1 --"]:
            self.assertEqual(self.client.get(self.url, {'q': query}).json(), {'results': []})

    def test_limit_and_no_duplicate_matches(self):
        for number in range(9):
            Product.objects.create(name=f'تست {number}', category='تست', description='نمونه', price=100)
        results = self.client.get(self.url, {'q': 'تست'}).json()['results']
        self.assertEqual(len(results), 6)
        self.assertEqual(len({item['url'] for item in results}), 6)

    def test_image_and_case_insensitive_search(self):
        self.product.name = 'Student Laptop'
        self.product.image = 'products/laptop.png'
        self.product.save()
        result = self.client.get(self.url, {'q': 'student'}).json()['results'][0]
        self.assertEqual(result['image'], '/media/products/laptop.png')

    def test_get_only(self):
        self.assertEqual(self.client.post(self.url, {'q': 'دانشجویی'}).status_code, 405)

    def test_search_markup_and_script(self):
        response = self.client.get(reverse('store:products'))
        self.assertContains(response, 'id="product-search"')
        self.assertContains(response, 'id="search-results"')
        self.assertContains(response, self.url)
        self.assertContains(response, 'js/search.js')
