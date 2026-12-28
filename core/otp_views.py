import json
from uuid import uuid4
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.contrib.auth import login
from django.db import IntegrityError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST
from .forms import OTPPhoneForm, OTPCodeForm
from .models import OTPChallenge, OTPThrottle
from .otp import issue_code, consume_code, challenge_state, OTPError


def current_challenge(request):
    challenge_id = request.session.get('otp_challenge')
    browser_id = request.session.get('otp_browser')
    if not challenge_id or not browser_id:
        return None
    return OTPChallenge.objects.filter(pk=challenge_id, browser_id=browser_id,
        purpose=request.session.get('otp_purpose', 'login'), phone=request.session.get('otp_phone', '')).first()


def access_error(request):
    mode = request.session.get('otp_purpose', 'login')
    if mode == 'link' and not request.user.is_authenticated:
        return JsonResponse({'error': 'برای اتصال شماره ابتدا وارد حساب شوید.'}, status=401)
    if mode == 'login' and request.user.is_authenticated:
        return JsonResponse({'error': 'شما وارد حساب هستید؛ برای اتصال شماره از پروفایل استفاده کنید.'}, status=409)
    return None


def state_response(request, extra=None, status=200):
    data = challenge_state(current_challenge(request))
    phone = request.session.get('otp_phone')
    if phone:
        now = timezone.now()
        bucket = OTPThrottle.objects.filter(key=f'phone:{phone}').first()
        if bucket and bucket.last_sent_at:
            resend_at = bucket.last_sent_at + timedelta(seconds=settings.OTP_RESEND_SECONDS)
            if bucket.count >= settings.OTP_PHONE_HOURLY_LIMIT and bucket.window_start + timedelta(hours=1) > now:
                resend_at = max(resend_at, bucket.window_start + timedelta(hours=1))
            data['resend_at'] = max(data.get('resend_at') or 0, resend_at.timestamp() * 1000)
    ip_bucket = OTPThrottle.objects.filter(key=f"ip:{request.META.get('REMOTE_ADDR', 'unknown')}").first()
    if ip_bucket and ip_bucket.count >= settings.OTP_IP_HOURLY_LIMIT:
        deadline = ip_bucket.window_start + timedelta(hours=1)
        if deadline > timezone.now():
            data['resend_at'] = max(data.get('resend_at') or 0, deadline.timestamp() * 1000)
    data.update(extra or {})
    response = JsonResponse(data, status=status)
    response['Cache-Control'] = 'no-store'
    return response


@require_GET
def otp_page(request):
    mode = 'link' if request.GET.get('mode') == 'link' else 'login'
    if mode == 'link' and not request.user.is_authenticated:
        return redirect('store:login')
    if mode == 'login' and request.user.is_authenticated:
        return redirect('core:profile')
    if request.session.get('otp_purpose') != mode:
        request.session.pop('otp_challenge', None)
        request.session.pop('otp_phone', None)
    request.session['otp_purpose'] = mode
    request.session.setdefault('otp_browser', str(uuid4()))
    next_url = request.GET.get('next')
    if next_url is not None:
        request.session['otp_next'] = next_url if url_has_allowed_host_and_scheme(
            next_url, {request.get_host()}, require_https=request.is_secure()) else reverse('store:about')
    initial_state = json.loads(state_response(request).content)
    response = render(request, 'core/otp.html', {'otp_state': initial_state, 'link_mode': mode == 'link'})
    response['Cache-Control'] = 'no-store'
    return response


@require_GET
def otp_status(request):
    error = access_error(request)
    return error if error is not None else state_response(request)


@sensitive_post_parameters('phone', 'code')
@require_POST
def otp_send(request):
    error = access_error(request)
    if error is not None:
        return error
    request.session.setdefault('otp_browser', str(uuid4()))
    form = OTPPhoneForm({'phone': request.session.get('otp_phone', '')} if request.POST.get('resend') == '1' else request.POST)
    if not form.is_valid():
        return state_response(request, {'errors': form.errors.get_json_data()}, 422)
    phone = form.cleaned_data['phone']
    request.session['otp_phone'] = phone
    mode = request.session.get('otp_purpose', 'login')
    try:
        challenge = issue_code(phone, mode, request.user if mode == 'link' else None,
            request.session['otp_browser'], request.META.get('REMOTE_ADDR', 'unknown'))
    except OTPError as error:
        if error.challenge:
            request.session['otp_challenge'] = str(error.challenge.pk)
        if error.status >= 500:
            request.session.save()
        response = state_response(request, {'error': str(error), 'retry_after': error.retry_after}, error.status)
        if error.retry_after:
            response['Retry-After'] = str(error.retry_after)
        return response
    request.session['otp_challenge'] = str(challenge.pk)
    return state_response(request, {'message': 'کد تأیید ارسال شد.'})


@sensitive_post_parameters('phone', 'code')
@require_POST
def otp_verify(request):
    error = access_error(request)
    if error is not None:
        return error
    form = OTPCodeForm(request.POST)
    if not form.is_valid():
        return state_response(request, {'errors': form.errors.get_json_data()}, 422)
    challenge = current_challenge(request)
    if not challenge:
        return state_response(request, {'error': 'ابتدا کد تأیید درخواست کنید.'}, 422)
    try:
        user, error = consume_code(challenge.pk, request.session['otp_browser'], form.cleaned_data['code'],
            request.user if request.user.is_authenticated else None)
    except IntegrityError:
        return state_response(request, {'error': 'تأیید شماره انجام نشد؛ دوباره تلاش کنید.'}, 409)
    if error:
        return state_response(request, {'error': error}, 422)
    mode = request.session.get('otp_purpose', 'login')
    next_url = reverse('core:profile') if mode == 'link' else request.session.get('otp_next', reverse('store:about'))
    if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
        next_url = reverse('store:about')
    if mode == 'login':
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    for key in ['otp_challenge', 'otp_phone', 'otp_browser', 'otp_purpose', 'otp_next']:
        request.session.pop(key, None)
    return JsonResponse({'redirect': next_url, 'message': 'شماره موبایل تأیید شد.'})


@require_POST
def otp_change_phone(request):
    request.session.pop('otp_challenge', None)
    request.session.pop('otp_phone', None)
    return state_response(request)
