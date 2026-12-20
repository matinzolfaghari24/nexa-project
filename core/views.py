from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_http_methods
from .forms import ProfilePhotoForm
from .models import Profile


@login_required(login_url='store:login')
@require_http_methods(['GET', 'POST'])
def profile(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    old_name = profile.avatar.name
    storage = profile.avatar.storage
    form = ProfilePhotoForm(request.POST if request.method == 'POST' else None, request.FILES, instance=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()
        if old_name and old_name != profile.avatar.name:
            storage.delete(old_name)
        messages.success(request, 'عکس پروفایل ذخیره شد.')
        return redirect('core:profile')
    return render(request, 'core/profile.html', {'profile': profile, 'form': form})


@login_required(login_url='store:login')
@require_POST
def delete_avatar(request):
    profile = Profile.objects.filter(user=request.user).first()
    if profile and profile.avatar:
        name, storage = profile.avatar.name, profile.avatar.storage
        profile.avatar = ''
        profile.save(update_fields=['avatar'])
        storage.delete(name)
    messages.success(request, 'عکس پروفایل حذف شد.')
    return redirect('core:profile')
