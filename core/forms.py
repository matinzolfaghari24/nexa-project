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
