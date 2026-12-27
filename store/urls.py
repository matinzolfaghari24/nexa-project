from django.urls import path
from . import views

app_name = 'store'

urlpatterns = [
    path('checkout/buyer/', views.checkout_buyer, name='checkout_buyer'),
    path('checkout/address/', views.checkout_address, name='checkout_address'),
    path('checkout/review/', views.checkout_review, name='checkout_review'),
    path('addresses/', views.addresses, name='addresses'),
    path('addresses/<int:pk>/edit/', views.addresses, name='edit_address'),
    path('addresses/<int:pk>/delete/', views.delete_address, name='delete_address'),
    path('orders/<int:pk>/payment/', views.payment, name='payment'),
    path('checkout/', views.checkout, name='checkout'),
    path('orders/', views.order_list, name='orders'),
    path('orders/<int:pk>/', views.order_detail, name='order_detail'),
    path('favorites/', views.favorites, name='favorites'),
    path('products/<int:pk>/like/', views.like_product, name='like_product'),
    path('products/<int:pk>/unlike/', views.unlike_product, name='unlike_product'),
    path('', views.about, name='about'),
    path('about/', views.about, name='about'),
    path('products/search/', views.product_search, name='product_search'),
    path('products/', views.products, name='products'),
    path('products/<int:pk>/', views.product_detail, name='product_detail'),
    path('cart/<int:pk>/quantity/', views.update_cart_quantity, name='update_cart_quantity'),
    path('cart/', views.cart, name='cart'),
    path('cart/add/<int:pk>/', views.add_to_cart, name='add_to_cart'),
    path('cart/remove/<int:pk>/', views.remove_from_cart, name='remove_from_cart'),
    path('contact/', views.contact, name='contact'),
    path('logout/', views.logout_view, name='logout'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register, name='register'),
]
