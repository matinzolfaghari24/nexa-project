from django.utils import timezone
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import login, authenticate, logout
from .models import Product, CartItem, ProductLike, Order, Address
from .forms import DeliveryForm, AddressForm, AddressSelectionForm, ReviewForm, DemoPaymentForm, CartQuantityForm, BuyerNameForm
from .orders import checkout_signature, place_order, address_snapshot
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
        if is_ajax(request):
            return JsonResponse({'error': 'لطفاً وارد حساب کاربری شوید.'}, status=401)
        next_url = reverse('store:product_detail', args=[pk])
        return redirect(reverse('store:login') + '?' + urlencode({'next': next_url}))
    product = get_object_or_404(Product, pk=pk)
    if not product.is_available:
        if is_ajax(request):
            return JsonResponse({'error': 'این محصول موجود نیست.'}, status=422)
        messages.error(request, 'این محصول موجود نیست.')
        return redirect('store:product_detail', pk=pk)
    item, created = CartItem.objects.get_or_create(user=request.user, product=product)
    if not created:

        if item.quantity >= 99:
            if is_ajax(request):
                return JsonResponse({'error': 'حداکثر تعداد هر محصول ۹۹ عدد است.'}, status=422)
            messages.error(request, 'حداکثر تعداد هر محصول ۹۹ عدد است.')
            return redirect('store:cart')
        CartItem.objects.filter(pk=item.pk, quantity__lt=99).update(quantity=F('quantity') + 1)
    if is_ajax(request):
        return JsonResponse({'message': 'محصول به سبد خرید اضافه شد.'})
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
    if is_ajax(request):
        return JsonResponse(cart_totals(request.user))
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
    draft = request.session.get('checkout_draft', {})
    form = DeliveryForm(request.POST if request.method == 'POST' else None, initial=draft)
    if request.method == 'POST' and form.is_valid():
        request.session['checkout_draft'] = form.cleaned_data
        target = checkout_next_step(request)
        return step_redirect(request, target)
    if request.method == 'POST' and is_ajax(request):
        return JsonResponse({'errors': form.errors.get_json_data()}, status=422)
    return render(request, 'store/checkout_delivery.html', {'form': form})


@login_required(login_url='store:login')
@require_http_methods(['GET', 'POST'])
def checkout_address(request):
    if not buyer_has_name(request.user):
        return step_redirect(request, 'store:checkout_buyer')
    draft = request.session.get('checkout_draft', {})
    if draft.get('delivery_method') not in [Order.Delivery.POST, Order.Delivery.COURIER]:
        return redirect('store:checkout')
    form = AddressSelectionForm(request.user, request.POST if request.method == 'POST' else None,
                                initial={'address': draft.get('address_id')})
    if request.method == 'POST' and form.is_valid():
        request.session['checkout_draft'] = {**draft, 'address_id': form.cleaned_data['address'].pk}
        return step_redirect(request, 'store:checkout_review')
    if request.method == 'POST' and is_ajax(request):
        return JsonResponse({'errors': form.errors.get_json_data()}, status=422)
    return render(request, 'store/checkout_address.html', {'form': form, 'addresses': form.fields['address'].queryset})


@login_required(login_url='store:login')
@require_http_methods(['GET', 'POST'])
def checkout_review(request):
    if not buyer_has_name(request.user):
        return step_redirect(request, 'store:checkout_buyer')
    items = list(CartItem.objects.filter(user=request.user).select_related('product').order_by('pk'))
    draft = request.session.get('checkout_draft', {})
    delivery = None
    if request.method == 'GET':
        if draft.get('delivery_method') == Order.Delivery.PICKUP and draft.get('recipient') and draft.get('phone'):
            delivery = {**draft, 'address': 'دریافت حضوری', 'postal_code': ''}
        elif draft.get('delivery_method') in [Order.Delivery.POST, Order.Delivery.COURIER]:
            address = Address.objects.filter(user=request.user, pk=draft.get('address_id')).first()
            if not address:
                return redirect('store:checkout_address')
            delivery = address_snapshot(address, draft['delivery_method'])
        else:
            return redirect('store:checkout')
    form = ReviewForm(request.POST if request.method == 'POST' else None,
                      initial={'checkout': checkout_signature(request.user, items, delivery)})
    if request.method == 'POST' and form.is_valid():
        try:
            order = place_order(request.user, form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return step_redirect(request, 'store:payment', pk=order.pk)
    if request.method == 'POST' and is_ajax(request):
        return JsonResponse({'errors': form.errors.get_json_data()}, status=422)
    return render(request, 'store/checkout.html', {'form': form, 'items': items, 'delivery': delivery,
        'total': sum(item.total_price for item in items)})


@login_required(login_url='store:login')
@require_http_methods(['GET', 'POST'])
def addresses(request, pk=None):
    address = get_object_or_404(Address, pk=pk, user=request.user) if pk else None
    form = AddressForm(request.POST if request.method == 'POST' else None, instance=address)
    if request.method == 'POST' and form.is_valid():
        address = form.save(commit=False)
        address.user = request.user
        address.save()
        messages.success(request, 'آدرس ذخیره شد.')
        return redirect('store:addresses')
    return render(request, 'store/addresses.html', {'form': form, 'addresses': Address.objects.filter(user=request.user), 'editing': address})


@login_required(login_url='store:login')
@require_POST
def delete_address(request, pk):
    get_object_or_404(Address, pk=pk, user=request.user).delete()
    messages.success(request, 'آدرس حذف شد؛ سفارش‌های قبلی تغییری نمی‌کنند.')
    return redirect('store:addresses')


@login_required(login_url='store:login')
@require_http_methods(['GET', 'POST'])
def payment(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    if order.is_paid or order.status == Order.Status.CANCELLED:
        return redirect('store:order_detail', pk=order.pk)
    form = DemoPaymentForm(request.POST if request.method == 'POST' else None,
                           initial={'token': order.checkout_token, 'gateway': order.payment_gateway or Order.Gateway.MELLAT})
    if request.method == 'POST' and form.is_valid():
        if form.cleaned_data['token'] != order.checkout_token:
            form.add_error(None, 'درخواست پرداخت نامعتبر است.')
        else:
            if form.cleaned_data['result'] == 'success':
                Order.objects.filter(pk=order.pk, user=request.user, paid_at__isnull=True).exclude(
                    status=Order.Status.CANCELLED).update(paid_at=timezone.now(), payment_is_demo=True, payment_gateway=form.cleaned_data['gateway'])
                messages.success(request, 'پرداخت شبیه‌سازی‌شده موفق بود؛ هیچ وجه واقعی دریافت نشد.')
            else:
                Order.objects.filter(pk=order.pk, user=request.user, paid_at__isnull=True).update(payment_gateway=form.cleaned_data['gateway'])
                messages.error(request, 'پرداخت انجام نشد؛ می‌توانید دوباره تلاش کنید.')
            return redirect('store:order_detail', pk=order.pk)
    return render(request, 'store/payment.html', {'order': order, 'form': form})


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


def is_ajax(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def step_redirect(request, name, **kwargs):
    if is_ajax(request):
        return JsonResponse({'redirect': reverse(name, kwargs=kwargs)})
    return redirect(name, **kwargs)


def cart_totals(user):
    items = CartItem.objects.filter(user=user).select_related('product')
    return {'total': sum(item.total_price for item in items), 'count': items.count()}


@login_required(login_url='store:login')
@require_POST
def update_cart_quantity(request, pk):
    item = get_object_or_404(CartItem, pk=pk, user=request.user)
    form = CartQuantityForm(request.POST)
    if not form.is_valid() or not item.product.is_available:
        error = 'تعداد باید عدد صحیح بین ۱ و ۹۹ باشد.' if form.errors else 'این محصول موجود نیست.'
        if is_ajax(request):
            return JsonResponse({'error': error}, status=422)
        messages.error(request, error)
        return redirect('store:cart')
    item.quantity = form.cleaned_data['quantity']
    item.save(update_fields=['quantity'])
    if is_ajax(request):
        return JsonResponse({**cart_totals(request.user), 'quantity': item.quantity, 'line_total': item.total_price})
    return redirect('store:cart')


def buyer_has_name(user):
    return bool(user.first_name.strip() and user.last_name.strip())


def checkout_next_step(request):
    if not buyer_has_name(request.user):
        return 'store:checkout_buyer'
    return 'store:checkout_review' if request.session.get('checkout_draft', {}).get('delivery_method') == Order.Delivery.PICKUP else 'store:checkout_address'


@login_required(login_url='store:login')
@require_http_methods(['GET', 'POST'])
def checkout_buyer(request):
    if not request.session.get('checkout_draft', {}).get('delivery_method'):
        return step_redirect(request, 'store:checkout')
    if buyer_has_name(request.user):
        return step_redirect(request, checkout_next_step(request))
    form = BuyerNameForm(request.POST if request.method == 'POST' else None, instance=request.user)
    for name in ['first_name', 'last_name']:
        if getattr(request.user, name).strip():
            form.fields[name].disabled = True
    if request.method == 'POST' and form.is_valid():
        form.save()
        return step_redirect(request, checkout_next_step(request))
    if request.method == 'POST' and is_ajax(request):
        return JsonResponse({'errors': form.errors.get_json_data()}, status=422)
    return render(request, 'store/checkout_buyer.html', {'form': form})
