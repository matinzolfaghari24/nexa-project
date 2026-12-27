from django import forms
from django.core.validators import RegexValidator
from .models import Order


class CheckoutForm(forms.ModelForm):
    checkout = forms.CharField(widget=forms.HiddenInput)
    phone = forms.CharField(label='شماره موبایل', max_length=11,
                            validators=[RegexValidator(r'\A09[0-9]{9}\Z', 'شماره موبایل ۱۱ رقمی با 09 وارد کنید.')])
    postal_code = forms.CharField(label='کد پستی', max_length=10,
                                  validators=[RegexValidator(r'\A[0-9]{10}\Z', 'کد پستی باید ۱۰ رقم باشد.')])

    class Meta:
        model = Order
        fields = ['recipient', 'phone', 'address', 'postal_code']
        widgets = {'address': forms.Textarea(attrs={'rows': 3})}

