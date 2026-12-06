from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import login, authenticate
from .models import Product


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
            return redirect('store:about')

        messages.error(request, 'نام کاربری یا رمز عبور اشتباه است.')

    return render(request, 'store/login.html')

# تمام محصولات را از دیتابیس می‌گیریم و به قالب می‌دهیم.
def products(request):
    products = Product.objects.all()
    return render(request, 'store/products.html', {'products': products})


# اگر شناسه محصول وجود نداشته باشد، صفحه ۴۰۴ نمایش داده می‌شود.
def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'store/product_detail.html', {'product': product})
