import requests
from django.conf import settings


class SmsSendError(Exception):
    pass


def send_otp(phone, code):
    if not settings.SMS_IR_API_KEY or not settings.SMS_IR_TEMPLATE_ID:
        raise SmsSendError('سرویس پیامک هنوز تنظیم نشده است.')
    try:
        response = requests.post(
            'https://api.sms.ir/v1/send/verify',
            headers={'X-API-KEY': settings.SMS_IR_API_KEY, 'Accept': 'application/json'},
            json={'mobile': phone, 'templateId': int(settings.SMS_IR_TEMPLATE_ID),
                  'parameters': [{'name': settings.SMS_IR_CODE_PARAMETER, 'value': code}]},
            timeout=(3, 8), allow_redirects=False,
        )
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict) or body.get('status') != 1:
            raise SmsSendError('ارسال پیامک انجام نشد؛ بعداً دوباره تلاش کنید.')
    except (requests.RequestException, ValueError, TypeError):
        raise SmsSendError('ارتباط با سرویس پیامک برقرار نشد؛ بعداً دوباره تلاش کنید.') from None
