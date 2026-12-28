from datetime import timedelta
from unittest.mock import patch
import requests
from django.contrib.auth.models import User
from django.contrib.auth.hashers import check_password
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import PhoneIdentity, OTPChallenge, OTPThrottle
from .sms import send_otp, SmsSendError


class OTPTests(TestCase):
    def setUp(self):
        self.sender = patch('core.otp.send_otp').start()
        self.addCleanup(patch.stopall)
        patch('core.otp.secrets.randbelow', return_value=123456).start()
        self.phone = '09123456789'
        self.page = reverse('core:otp')
        self.send = reverse('core:otp_send')
        self.verify = reverse('core:otp_verify')
        self.status = reverse('core:otp_status')
        self.client.get(self.page)

    def send_code(self, phone=None, client=None):
        return (client or self.client).post(self.send, {'phone': phone or self.phone})

    def age_cooldown(self):
        OTPThrottle.objects.update(last_sent_at=timezone.now() - timedelta(seconds=61))

    def test_valid_new_user_created_only_after_verification_and_hash_storage(self):
        response = self.send_code()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())
        challenge = OTPChallenge.objects.get()
        self.assertNotEqual(challenge.code_hash, '123456')
        self.assertTrue(check_password('123456', challenge.code_hash))
        self.assertNotContains(response, '123456')
        response = self.client.post(self.verify, {'code': '۱۲۳۴۵۶'})
        self.assertEqual(response.status_code, 200)
        user = User.objects.get()
        self.assertFalse(user.has_usable_password())
        self.assertEqual(PhoneIdentity.objects.get(phone=self.phone).user, user)
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_existing_identity_logs_into_same_user(self):
        user = User.objects.create_user(username='existing')
        PhoneIdentity.objects.create(user=user, phone=self.phone)
        self.send_code()
        self.client.post(self.verify, {'code': '123456'})
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_inactive_user_cannot_login(self):
        user = User.objects.create_user(username='inactive', is_active=False)
        PhoneIdentity.objects.create(user=user, phone=self.phone)
        self.send_code()
        response = self.client.post(self.verify, {'code': '123456'})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_wrong_expired_and_consumed_codes(self):
        self.send_code()
        self.assertEqual(self.client.post(self.verify, {'code': '000000'}).status_code, 422)
        challenge = OTPChallenge.objects.get()
        self.assertEqual(challenge.attempts, 1)
        challenge.expires_at = timezone.now() - timedelta(seconds=1)
        challenge.save()
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).status_code, 422)
        challenge.expires_at = timezone.now() + timedelta(seconds=120)
        challenge.consumed_at = timezone.now()
        challenge.save()
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).status_code, 422)
        self.assertFalse(User.objects.exists())

    def test_attempt_limit_and_one_time_use(self):
        self.send_code()
        for _ in range(5):
            self.assertEqual(self.client.post(self.verify, {'code': '000000'}).status_code, 422)
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).status_code, 422)
        self.assertFalse(User.objects.exists())
        self.assertEqual(OTPChallenge.objects.get().attempts, 5)

    def test_replay_fails_after_success(self):
        self.send_code()
        challenge = OTPChallenge.objects.get()
        from .otp import consume_code
        user, error = consume_code(challenge.pk, challenge.browser_id, '123456')
        self.assertIsNotNone(user)
        self.assertIsNone(error)
        user, error = consume_code(challenge.pk, challenge.browser_id, '123456')
        self.assertIsNone(user)
        self.assertIsNotNone(error)
        self.assertEqual(User.objects.count(), 1)

    def test_session_binding_prevents_cross_browser_verification(self):
        self.send_code()
        other = Client()
        other.get(self.page)
        session = other.session
        session['otp_challenge'] = str(OTPChallenge.objects.get().pk)
        session['otp_phone'] = self.phone
        session.save()
        self.assertEqual(other.post(self.verify, {'code': '123456'}).status_code, 422)
        self.assertFalse(User.objects.exists())

    def test_refresh_preserves_deadlines_and_remaining_time(self):
        initial = self.send_code().json()
        challenge = OTPChallenge.objects.get()
        future = timezone.now() + timedelta(seconds=20)
        with patch('core.otp.timezone.now', return_value=future):
            state = self.client.get(self.status).json()
            page = self.client.get(self.page)
        self.assertEqual(state['resend_at'], initial['resend_at'])
        self.assertEqual(state['expires_at'], initial['expires_at'])
        self.assertGreater(state['server_now'], initial['server_now'])
        remaining = (state['resend_at'] - state['server_now']) / 1000
        self.assertGreater(remaining, 35)
        self.assertLessEqual(remaining, 40)
        self.assertContains(page, 'otp-initial-state')
        self.assertEqual(page.context['otp_state']['stage'], 'code')
        self.assertEqual(OTPChallenge.objects.count(), 1)
        self.assertEqual(challenge.pk, OTPChallenge.objects.get().pk)
        self.assertEqual(page['Cache-Control'], 'no-store')

    def test_resend_cooldown_global_per_phone_and_old_code_invalidated(self):
        self.send_code()
        old = OTPChallenge.objects.get()
        self.assertEqual(self.client.post(self.send, {'resend': '1'}).status_code, 429)
        other = Client()
        other.get(self.page)
        self.assertEqual(self.send_code(client=other).status_code, 429)
        self.assertEqual(self.sender.call_count, 1)
        self.age_cooldown()
        self.assertEqual(self.client.post(self.send, {'resend': '1'}).status_code, 200)
        old.refresh_from_db()
        self.assertIsNotNone(old.consumed_at)
        self.assertEqual(OTPChallenge.objects.count(), 2)

    @override_settings(OTP_PHONE_HOURLY_LIMIT=2, OTP_IP_HOURLY_LIMIT=20)
    def test_phone_rate_limit(self):
        self.send_code()
        self.age_cooldown()
        self.send_code()
        self.age_cooldown()
        response = self.send_code()
        self.assertEqual(response.status_code, 429)
        self.assertGreater(response.json()['retry_after'], 3000)
        self.assertEqual(self.sender.call_count, 2)

    @override_settings(OTP_IP_HOURLY_LIMIT=2)
    def test_ip_rate_limit_and_ignores_untrusted_forwarded_ip(self):
        self.send_code('09111111111')
        self.send_code('09222222222')
        response = self.client.post(self.send, {'phone': '09333333333'}, HTTP_X_FORWARDED_FOR='203.0.113.10')
        self.assertEqual(response.status_code, 429)
        self.assertEqual(self.sender.call_count, 2)

    def test_failed_sms_never_authenticates_and_refresh_keeps_cooldown(self):
        self.sender.side_effect = SmsSendError('ارسال انجام نشد')
        response = self.send_code()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).status_code, 422)
        self.assertFalse(User.objects.exists())
        state = self.client.get(self.status).json()
        self.assertGreater(state['resend_at'], state['server_now'])
        self.assertFalse(state['usable'])
        self.assertEqual(self.send_code().status_code, 429)

    def test_phone_normalization_and_invalid_inputs(self):
        self.assertEqual(self.send_code('+۹۸۹۱۲۳۴۵۶۷۸۹').status_code, 200)
        self.assertEqual(OTPChallenge.objects.get().phone, self.phone)
        for phone in ['123', 'hello', '02112345678', '<script>']:
            self.assertEqual(self.send_code(phone).status_code, 422)
        self.assertEqual(self.client.post(self.verify, {'code': 'ab12'}).status_code, 422)

    def test_linking_existing_account_requires_code_and_preserves_user(self):
        user = User.objects.create_user(username='password-user', password='test-pass-123')
        self.client.force_login(user)
        self.client.get(self.page + '?mode=link')
        self.send_code()
        self.assertFalse(PhoneIdentity.objects.exists())
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).json()['redirect'], reverse('core:profile'))
        self.assertEqual(PhoneIdentity.objects.get().user, user)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(self.send_code().status_code, 409)

    def test_cannot_link_someone_elses_verified_phone(self):
        user = User.objects.create_user(username='owner')
        other = User.objects.create_user(username='other')
        PhoneIdentity.objects.create(user=other, phone=self.phone)
        self.client.force_login(user)
        self.client.get(self.page + '?mode=link')
        self.send_code()
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).status_code, 422)
        self.assertEqual(PhoneIdentity.objects.get().user, other)

    def test_safe_next_redirect_and_change_phone_does_not_bypass_rate_limit(self):
        self.client.get(self.page + '?next=https://example.com/')
        self.send_code()
        self.client.post(reverse('core:otp_change'))
        self.assertEqual(self.client.get(self.status).json()['stage'], 'phone')
        self.assertEqual(self.send_code().status_code, 429)
        self.age_cooldown()
        self.send_code()
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).json()['redirect'], reverse('store:about'))

    def test_internal_next_is_preserved(self):
        self.client.get(self.page + '?next=/cart/')
        self.send_code()
        self.assertEqual(self.client.post(self.verify, {'code': '123456'}).json()['redirect'], '/cart/')

    def test_csrf_and_post_only(self):
        strict = Client(enforce_csrf_checks=True)
        strict.get(self.page)
        for url in [self.send, self.verify, reverse('core:otp_change')]:
            self.assertEqual(strict.post(url).status_code, 403)
            self.assertEqual(self.client.get(url).status_code, 405)
        token = strict.cookies['csrftoken'].value
        self.assertEqual(strict.post(self.send, {'phone': self.phone, 'csrfmiddlewaretoken': token}).status_code, 200)
        self.assertEqual(strict.post(self.verify, {'code': '123456', 'csrfmiddlewaretoken': token}).status_code, 200)


@override_settings(SMS_IR_API_KEY='test-api-key', SMS_IR_TEMPLATE_ID='12345', SMS_IR_CODE_PARAMETER='Code')
class SMSAdapterTests(TestCase):
    @patch('core.sms.requests.post')
    def test_request_payload_and_timeout(self, post):
        post.return_value.json.return_value = {'status': 1}
        send_otp('09123456789', '123456')
        args, kwargs = post.call_args
        self.assertEqual(args[0], 'https://api.sms.ir/v1/send/verify')
        self.assertEqual(kwargs['headers']['X-API-KEY'], 'test-api-key')
        self.assertEqual(kwargs['json'], {'mobile': '09123456789', 'templateId': 12345,
            'parameters': [{'name': 'Code', 'value': '123456'}]})
        self.assertEqual(kwargs['timeout'], (3, 8))
        self.assertFalse(kwargs['allow_redirects'])

    @patch('core.sms.requests.post')
    def test_http_network_invalid_json_and_api_errors(self, post):
        for error in [requests.Timeout(), requests.ConnectionError(), requests.HTTPError()]:
            post.side_effect = error
            with self.assertRaises(SmsSendError):
                send_otp('09123456789', '123456')
        post.side_effect = None
        for body in [{'status': 0}, [], None]:
            post.return_value.json.return_value = body
            with self.assertRaises(SmsSendError):
                send_otp('09123456789', '123456')
        post.return_value.json.side_effect = ValueError()
        with self.assertRaises(SmsSendError):
            send_otp('09123456789', '123456')

    @override_settings(SMS_IR_API_KEY='')
    @patch('core.sms.requests.post')
    def test_missing_configuration_sends_nothing(self, post):
        with self.assertRaises(SmsSendError):
            send_otp('09123456789', '123456')
        post.assert_not_called()
