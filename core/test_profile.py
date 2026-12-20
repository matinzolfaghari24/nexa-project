import tempfile
from io import BytesIO
from PIL import Image
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from .models import Profile


def photo(name='photo.png'):
    output = BytesIO()
    Image.new('RGB', (600, 600), 'purple').save(output, format='PNG')
    return SimpleUploadedFile(name, output.getvalue(), content_type='image/png')


class ProfileTests(TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.override = override_settings(MEDIA_ROOT=self.directory.name)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.user = User.objects.create_user(username='profile-owner')
        self.other = User.objects.create_user(username='other-profile')
        self.url = reverse('core:profile')
        self.delete_url = reverse('core:delete_avatar')

    def test_login_required(self):
        for url in [self.url, self.delete_url]:
            self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertFalse(Profile.objects.exists())

    def test_upload_replace_delete_and_header(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url), 'هنوز عکس پروفایل ندارید.')
        self.assertRedirects(self.client.post(self.url, {'avatar': photo()}), self.url)
        profile = Profile.objects.get(user=self.user)
        storage, old_name = profile.avatar.storage, profile.avatar.name
        self.assertTrue(storage.exists(old_name))
        with profile.avatar.open('rb') as saved:
            with Image.open(saved) as image:
                self.assertEqual(image.size, (512, 512))
                self.assertEqual(image.format, 'PNG')
        self.assertContains(self.client.get(reverse('store:about')), profile.avatar.url)
        self.client.post(self.url, {'avatar': photo()})
        profile.refresh_from_db()
        self.assertNotEqual(old_name, profile.avatar.name)
        self.assertFalse(storage.exists(old_name))
        current_name = profile.avatar.name
        self.assertRedirects(self.client.post(self.delete_url), self.url)
        profile.refresh_from_db()
        self.assertFalse(profile.avatar)
        self.assertFalse(storage.exists(current_name))
        self.assertRedirects(self.client.post(self.delete_url), self.url)

    def test_invalid_upload_preserves_current_image(self):
        self.client.force_login(self.user)
        self.client.post(self.url, {'avatar': photo()})
        profile = Profile.objects.get(user=self.user)
        old_name = profile.avatar.name
        response = self.client.post(self.url, {'avatar': SimpleUploadedFile('fake.png', b'not-image')})
        self.assertTrue(response.context['form'].errors)
        self.assertTrue(self.client.post(self.url, {}).context['form'].errors)
        profile.refresh_from_db()
        self.assertEqual(profile.avatar.name, old_name)
        self.assertTrue(profile.avatar.storage.exists(old_name))

    def test_size_and_format_validation(self):
        from .forms import ProfilePhotoForm
        oversized = photo()
        oversized.size = 3 * 1024 * 1024
        form = ProfilePhotoForm(data={}, files={'avatar': oversized})
        self.assertFalse(form.is_valid())
        output = BytesIO()
        Image.new('RGB', (20, 20)).save(output, format='GIF')
        form = ProfilePhotoForm(data={}, files={'avatar': SimpleUploadedFile('photo.gif', output.getvalue())})
        self.assertFalse(form.is_valid())

    def test_cannot_modify_other_users_photo(self):
        self.client.force_login(self.other)
        self.client.post(self.url, {'avatar': photo()})
        other_profile = Profile.objects.get(user=self.other)
        other_name = other_profile.avatar.name
        self.client.force_login(self.user)
        self.client.post(self.url, {'avatar': photo(), 'user': self.other.pk})
        self.client.post(self.delete_url, {'user': self.other.pk})
        other_profile.refresh_from_db()
        self.assertEqual(other_profile.avatar.name, other_name)
        self.assertTrue(other_profile.avatar.storage.exists(other_name))

    def test_post_only_delete_and_csrf(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.delete_url).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.url, {'avatar': photo()}).status_code, 403)
        self.assertEqual(client.post(self.delete_url).status_code, 403)
        client.get(self.url)
        token = client.cookies['csrftoken'].value
        self.assertRedirects(client.post(self.url, {'avatar': photo(), 'csrfmiddlewaretoken': token}), self.url)
        self.assertTrue(Profile.objects.get(user=self.user).avatar)
