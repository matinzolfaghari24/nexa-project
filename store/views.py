from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import login, authenticate, logout
from .models import Product, CartItem, ProductLike, Order
from .forms import CheckoutForm
from .orders import checkout_signature, place_order
from django.core.exceptions import ValidationError
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST, require_GET, require_http_methods
from django.utils.http import url_has_allowed_host_and_scheme
from django.urls import reverse
from django.db.models import F, Q
from django.templatetags.static import static
from urllib.parse import urlencode


def about(request):
    return render(request, 'store/about.html')


def contact(request):
    if request.method == 'POST':
        messages.success(request, 'پیام شما دریافت شد.')
        return redirect('store:contact')

    return render(request, 'store/contact.html')


def register(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        login(request, user)

        return redirect('store:about')

    return render(request, 'store/register.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user:
            login(request, user)

            next_url = request.GET.get('next', '')
            if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                return redirect(next_url)
            return redirect('store:about')

        messages.error(request, 'نام کاربری یا رمز عبور اشتباه است.')

    return render(request, 'store/login.html')


def products(request):
    products = Product.objects.all()
    return render(request, 'store/products.html', {'products': products, 'liked_ids': liked_product_ids(request)})



def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'store/product_detail.html', {'product': product, 'liked_ids': liked_product_ids(request)})


@require_POST
def add_to_cart(request, pk):

    if not request.user.is_authenticated:
        next_url = reverse('store:product_detail', args=[pk])
        return redirect(reverse('store:login') + '?' + urlencode({'next': next_url}))
    product = get_object_or_404(Product, pk=pk)
    if not product.is_available:
        messages.error(request, 'این محصول موجود نیست.')
        return redirect('store:product_detail', pk=pk)
    item, created = CartItem.objects.get_or_create(user=request.user, product=product)
    if not created:

        CartItem.objects.filter(pk=item.pk).update(quantity=F('quantity') + 1)
    messages.success(request, 'محصول به سبد خرید اضافه شد.')
    return redirect('store:cart')


@login_required(login_url='store:login')
def cart(request):

    items = CartItem.objects.filter(user=request.user).select_related('product')
    total = sum(item.total_price for item in items)
    return render(request, 'store/cart.html', {'items': items, 'total': total})


@login_required(login_url='store:login')
@require_POST
def remove_from_cart(request, pk):
    item = get_object_or_404(CartItem, pk=pk, user=request.user)
    item.delete()
    messages.success(request, 'محصول از سبد خرید حذف شد.')
    return redirect('store:cart')


@require_POST
def logout_view(request):

    logout(request)
    messages.success(request, 'با موفقیت از حساب کاربری خارج شدید.')
    return redirect('store:about')


def liked_product_ids(request):
    if request.user.is_authenticated:
        return set(ProductLike.objects.filter(user=request.user).values_list('product_id', flat=True))
    return set()


@login_required(login_url='store:login')
def favorites(request):
    products = Product.objects.filter(likes__user=request.user)
    return render(request, 'store/favorites.html', {
        'products': products, 'liked_ids': liked_product_ids(request),
    })


@require_POST
def like_product(request, pk):
    if not request.user.is_authenticated:
        return like_login_response(request)
    product = get_object_or_404(Product, pk=pk)

    ProductLike.objects.get_or_create(user=request.user, product=product)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'liked': True, 'count': product.like_count})
    return redirect('store:product_detail', pk=pk)


@require_POST
def unlike_product(request, pk):
    if not request.user.is_authenticated:
        return like_login_response(request)
    product = get_object_or_404(Product, pk=pk)
    ProductLike.objects.filter(user=request.user, product=product).delete()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'liked': False, 'count': product.like_count})
    return redirect('store:favorites')


def like_login_response(request):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'error': 'برای پسندیدن دوباره وارد حساب شوید.'}, status=401)
    return redirect(reverse('store:login') + '?' + urlencode({'next': request.path}))


@require_GET
def product_search(request):
    query = request.GET.get('q', '').strip()[:100]
    if len(query) < 2:
        return JsonResponse({'results': []})
    products = Product.objects.filter(Q(name__icontains=query) | Q(category__icontains=query))[:6]
    results = [
        {
            'name': product.name,
            'price': product.price,
            'image': product.image.url if product.image else static('images/no-image.png'),
            'url': reverse('store:product_detail', args=[product.pk]),
        }
        for product in products
    ]
    return JsonResponse({'results': results})


@login_required(login_url='store:login')
@require_http_methods(['GET', 'POST'])
def checkout(request):
    items = list(CartItem.objects.filter(user=request.user).select_related('product').order_by('pk'))
    form = CheckoutForm(request.POST if request.method == 'POST' else None,
                        initial={'checkout': checkout_signature(request.user, items)})
    if request.method == 'POST' and form.is_valid():
        try:
            order = place_order(request.user, form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect('store:order_detail', pk=order.pk)
    return render(request, 'store/checkout.html', {
        'form': form, 'items': items, 'total': sum(item.total_price for item in items),
    })


@login_required(login_url='store:login')
@require_GET
def order_list(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('details')
    return render(request, 'store/orders.html', {'orders': orders})


@login_required(login_url='store:login')
@require_GET
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related('details'), pk=pk, user=request.user)
    return render(request, 'store/order_detail.html', {'order': order})
