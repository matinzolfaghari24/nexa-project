import math
import secrets
from datetime import timedelta
from uuid import uuid4
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password, check_password
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from .models import PhoneIdentity, OTPChallenge, OTPThrottle
from .sms import send_otp, SmsSendError


class OTPError(Exception):
    def __init__(self, message, status=422, retry_after=0, challenge=None):
        self.challenge = challenge
        self.status = status
        self.retry_after = retry_after
        super().__init__(message)


@transaction.atomic
def reserve_challenge(phone, purpose, user, browser_id, ip):
    now = timezone.now()
    buckets = []
    for key, limit in [(f'phone:{phone}', settings.OTP_PHONE_HOURLY_LIMIT), (f'ip:{ip}', settings.OTP_IP_HOURLY_LIMIT)]:
        OTPThrottle.objects.get_or_create(key=key, defaults={'window_start': now})
        bucket = OTPThrottle.objects.select_for_update().get(key=key)
        if now >= bucket.window_start + timedelta(hours=1):
            bucket.count = 0
            bucket.window_start = now
        if bucket.count >= limit:
            wait = max(1, math.ceil((bucket.window_start + timedelta(hours=1) - now).total_seconds()))
            raise OTPError('تعداد درخواست‌ها زیاد است؛ بعداً تلاش کنید.', 429, wait)
        if key.startswith('phone:') and bucket.last_sent_at:
            wait = math.ceil((bucket.last_sent_at + timedelta(seconds=settings.OTP_RESEND_SECONDS) - now).total_seconds())
            if wait > 0:
                raise OTPError('برای ارسال مجدد کمی صبر کنید.', 429, wait)
        buckets.append(bucket)
    for bucket in buckets:
        bucket.count += 1
        bucket.last_sent_at = now
        bucket.save()
    OTPChallenge.objects.filter(phone=phone, consumed_at__isnull=True).update(consumed_at=now)
    code = f'{secrets.randbelow(1000000):06d}'
    challenge = OTPChallenge.objects.create(phone=phone, purpose=purpose, user=user,
        browser_id=browser_id, code_hash=make_password(code),
        expires_at=now + timedelta(seconds=settings.OTP_EXPIRY_SECONDS),
        resend_at=now + timedelta(seconds=settings.OTP_RESEND_SECONDS))
    return challenge, code


def issue_code(phone, purpose, user, browser_id, ip):
    if purpose == 'link' and PhoneIdentity.objects.filter(user=user).exists():
        raise OTPError('حساب شما قبلاً شماره تأییدشده دارد؛ تغییر شماره در این بخش مجاز نیست.')
    challenge, code = reserve_challenge(phone, purpose, user, browser_id, ip)
    try:
        send_otp(phone, code)
    except SmsSendError as error:
        OTPChallenge.objects.filter(pk=challenge.pk).update(consumed_at=timezone.now())
        raise OTPError(str(error), 503, settings.OTP_RESEND_SECONDS, challenge) from None
    OTPChallenge.objects.filter(pk=challenge.pk).update(sent=True)
    challenge.sent = True
    return challenge


def challenge_state(challenge):
    now = timezone.now()
    return {
        'stage': 'code' if challenge else 'phone',
        'phone': challenge.phone[:4] + '***' + challenge.phone[-4:] if challenge else '',
        'server_now': now.timestamp() * 1000,
        'resend_at': challenge.resend_at.timestamp() * 1000 if challenge else None,
        'expires_at': challenge.expires_at.timestamp() * 1000 if challenge else None,
        'attempts_left': max(0, settings.OTP_MAX_ATTEMPTS - challenge.attempts) if challenge else 0,
        'usable': bool(challenge and challenge.sent and not challenge.consumed_at and challenge.expires_at > now
                       and challenge.attempts < settings.OTP_MAX_ATTEMPTS),
    }


@transaction.atomic
def consume_code(challenge_id, browser_id, code, current_user=None):
    now = timezone.now()
    challenge = OTPChallenge.objects.select_for_update().filter(pk=challenge_id, browser_id=browser_id).first()
    if not challenge or not challenge.sent or challenge.consumed_at or challenge.expires_at <= now:
        return None, 'کد نامعتبر یا منقضی شده است؛ کد جدید درخواست کنید.'
    if challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
        return None, 'تعداد تلاش مجاز تمام شده است؛ کد جدید درخواست کنید.'
    if challenge.purpose == 'link' and (not current_user or challenge.user_id != current_user.pk):
        return None, 'درخواست متعلق به حساب فعلی نیست.'
    OTPChallenge.objects.filter(pk=challenge.pk).update(attempts=F('attempts') + 1)
    if not check_password(code, challenge.code_hash):
        return None, 'کد واردشده اشتباه است.'
    won = OTPChallenge.objects.filter(pk=challenge.pk, consumed_at__isnull=True, sent=True,
        expires_at__gt=timezone.now(), attempts__lte=settings.OTP_MAX_ATTEMPTS).update(consumed_at=timezone.now())
    if not won:
        return None, 'این کد دیگر قابل استفاده نیست.'
    identity = PhoneIdentity.objects.select_related('user').filter(phone=challenge.phone).first()
    if challenge.purpose == 'link':
        if identity or PhoneIdentity.objects.filter(user=current_user).exists():
            return None, 'اتصال این شماره به حساب ممکن نیست.'
        PhoneIdentity.objects.create(user=current_user, phone=challenge.phone)
        return current_user, None
    if identity:
        if not identity.user.is_active:
            return None, 'ورود به این حساب مجاز نیست.'
        return identity.user, None
    user = get_user_model().objects.create_user(username='mobile_' + uuid4().hex, password=None)
    PhoneIdentity.objects.create(user=user, phone=challenge.phone)
    return user, None
