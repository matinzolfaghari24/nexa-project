from django import forms
from django.core.validators import RegexValidator
from .models import Address, Order
from django.contrib.auth import get_user_model

phone_validator = RegexValidator(r'\A09[0-9]{9}\Z', 'شماره موبایل ۱۱ رقمی با 09 وارد کنید.')
postal_validator = RegexValidator(r'\A[0-9]{10}\Z', 'کد پستی باید ۱۰ رقم باشد.')


class AddressForm(forms.ModelForm):
    phone = forms.CharField(label='شماره موبایل', max_length=11, validators=[phone_validator])
    postal_code = forms.CharField(label='کد پستی', max_length=10, validators=[postal_validator])

    class Meta:
        model = Address
        fields = ['title', 'recipient', 'phone', 'address', 'postal_code']
        widgets = {'address': forms.Textarea(attrs={'rows': 3})}


class DeliveryForm(forms.Form):
    delivery_method = forms.ChoiceField(label='روش دریافت', choices=Order.Delivery.choices, widget=forms.RadioSelect)
    recipient = forms.CharField(label='نام تحویل‌گیرنده (فقط دریافت حضوری)', max_length=150, required=False)
    phone = forms.CharField(label='موبایل تحویل‌گیرنده (فقط دریافت حضوری)', max_length=11,
                            validators=[phone_validator], required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.is_bound and self.data.get('delivery_method') != Order.Delivery.PICKUP:
            self.fields['recipient'].disabled = True
            self.fields['phone'].disabled = True
            self.initial['recipient'] = ''
            self.initial['phone'] = ''

    def clean(self):
        data = super().clean()
        if data.get('delivery_method') == Order.Delivery.PICKUP:
            for name in ['recipient', 'phone']:
                if not data.get(name):
                    self.add_error(name, 'برای دریافت حضوری این فیلد الزامی است.')
        return data


class AddressSelectionForm(forms.Form):
    address = forms.ModelChoiceField(label='انتخاب آدرس', queryset=Address.objects.none(), widget=forms.RadioSelect)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['address'].queryset = Address.objects.filter(user=user)


class ReviewForm(forms.Form):
    checkout = forms.CharField(widget=forms.HiddenInput)


class DemoPaymentForm(forms.Form):
    gateway = forms.ChoiceField(label='انتخاب درگاه پرداخت', choices=Order.Gateway.choices, widget=forms.RadioSelect)
    result = forms.ChoiceField(choices=[('success', 'موفق'), ('failed', 'ناموفق'), ('cancel', 'انصراف')])
    token = forms.UUIDField(widget=forms.HiddenInput)


class CartQuantityForm(forms.Form):
    quantity = forms.IntegerField(label='تعداد', min_value=1, max_value=99)


class BuyerNameForm(forms.ModelForm):
    first_name = forms.CharField(label='نام خریدار', max_length=150)
    last_name = forms.CharField(label='نام خانوادگی خریدار', max_length=150)

    class Meta:
        model = get_user_model()
        fields = ['first_name', 'last_name']
