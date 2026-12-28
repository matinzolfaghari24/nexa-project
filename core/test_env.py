import os
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.test import SimpleTestCase
from dotenv import load_dotenv


class EnvironmentSettingsTests(SimpleTestCase):
    def load_settings(self, content, environment=None):
        settings_path = Path(__file__).resolve().parent.parent / 'config' / 'settings.py'
        with TemporaryDirectory() as directory:
            env_path = Path(directory) / '.env'
            env_path.write_text(content, encoding='utf-8')

            def load_test_file(path, **kwargs):
                self.assertEqual(path, settings_path.parent.parent / '.env')
                return load_dotenv(env_path, **kwargs)

            with patch.dict(os.environ, environment or {}, clear=True):
                with patch('dotenv.load_dotenv', side_effect=load_test_file):
                    return runpy.run_path(str(settings_path))

    def test_loads_sms_and_secret_settings_from_file(self):
        settings = self.load_settings(
            'SMS_IR_API_KEY=test-key\nSMS_IR_TEMPLATE_ID=123456\n'
            'SMS_IR_CODE_PARAMETER=CODE\nDJANGO_SECRET_KEY=test-${LITERAL}-secret\n'
        )
        self.assertEqual(settings['SMS_IR_API_KEY'], 'test-key')
        self.assertEqual(settings['SMS_IR_TEMPLATE_ID'], '123456')
        self.assertEqual(settings['SMS_IR_CODE_PARAMETER'], 'CODE')
        self.assertEqual(settings['SECRET_KEY'], 'test-${LITERAL}-secret')

    def test_process_environment_has_priority(self):
        settings = self.load_settings('SMS_IR_API_KEY=file-key\n', {'SMS_IR_API_KEY': 'process-key'})
        self.assertEqual(settings['SMS_IR_API_KEY'], 'process-key')

    def test_missing_values_keep_safe_sms_defaults(self):
        settings = self.load_settings('')
        self.assertEqual(settings['SMS_IR_API_KEY'], '')
        self.assertEqual(settings['SMS_IR_TEMPLATE_ID'], '')
        self.assertEqual(settings['SMS_IR_CODE_PARAMETER'], 'CODE')
