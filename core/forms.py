from io import BytesIO
from PIL import Image
from django import forms
from django.core.files.base import ContentFile
from .models import Profile


class ProfilePhotoForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['avatar']
        widgets = {'avatar': forms.FileInput(attrs={'accept': 'image/png,image/jpeg,image/webp'})}

    def clean_avatar(self):
        photo = self.cleaned_data.get('avatar')
        if not photo or not hasattr(photo, 'image'):
            raise forms.ValidationError('لطفاً یک عکس انتخاب کنید.')
        if photo.size > 2 * 1024 * 1024:
            raise forms.ValidationError('حجم عکس نباید بیشتر از ۲ مگابایت باشد.')
        if photo.image.format not in ['PNG', 'JPEG', 'WEBP']:
            raise forms.ValidationError('فقط عکس PNG، JPG یا WebP مجاز است.')
        if photo.image.width * photo.image.height > 16000000:
            raise forms.ValidationError('ابعاد عکس بیش از حد بزرگ است.')
        photo.seek(0)
        with Image.open(photo) as image:
            image = image.convert('RGBA')
            image.thumbnail((512, 512))
            output = BytesIO()
            image.save(output, format='PNG')
        return ContentFile(output.getvalue(), name='avatar.png')


def normalize_digits(value):
    return value.translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789'))


class OTPPhoneForm(forms.Form):
    phone = forms.CharField(label='شماره موبایل', max_length=20)

    def clean_phone(self):
        import re
        phone = normalize_digits(self.cleaned_data['phone']).replace(' ', '').replace('-', '')
        if phone.startswith('+98'):
            phone = '0' + phone[3:]
        elif phone.startswith('0098'):
            phone = '0' + phone[4:]
        if not re.fullmatch(r'09[0-9]{9}', phone):
            raise forms.ValidationError('شماره موبایل معتبر مانند 09123456789 وارد کنید.')
        return phone


class OTPCodeForm(forms.Form):
    code = forms.CharField(label='کد تأیید', max_length=6)

    def clean_code(self):
        import re
        code = normalize_digits(self.cleaned_data['code'])
        if not re.fullmatch(r'[0-9]{6}', code):
            raise forms.ValidationError('کد شش‌رقمی را وارد کنید.')
        return code
