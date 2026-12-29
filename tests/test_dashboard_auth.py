import base64
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app as web
import dashboard_auth_v1 as auth
from dashboard_auth_v1.__main__ import replace_password


def authorization(password):
    value = base64.b64encode(('any:' + password).encode()).decode()
    return {'Authorization': 'Basic ' + value}


class DashboardAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'password'
        replace_password(self.path, 'test-secret')
        self.env = patch.dict(os.environ, {'DASHBOARD_PASSWORD_FILE': str(self.path)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = web.app.test_client()

    def test_dashboard_protection_and_public_page(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        response = self.client.get('/?view=stats')
        self.assertEqual(response.status_code, 401)
        self.assertIn('Basic', response.headers['WWW-Authenticate'])
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(self.client.get('/?view=stats', headers=authorization('wrong')).status_code, 401)
        for query in ('?view=stats', '?view=stats&period=30', '?view=stats&view=other'):
            response = self.client.get('/' + query, headers=authorization('test-secret'))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(self.client.get('/?view=stats&view=other').status_code, 401)
        self.assertEqual(self.client.get('/?view=other&view=stats').status_code, 200)

    def test_missing_or_invalid_configuration_fails_closed(self):
        self.path.write_text('invalid')
        self.assertEqual(self.client.get('/?view=stats').status_code, 503)
        self.path.unlink()
        self.assertEqual(self.client.get('/?view=stats').status_code, 503)
        with patch.object(web, 'dashboard_auth', None):
            self.assertEqual(self.client.get('/').status_code, 200)
            self.assertEqual(self.client.get('/?view=stats').status_code, 503)

    def test_missing_external_component_does_not_disable_public_app(self):
        environment = dict(os.environ, DASHBOARD_AUTH_DIR=str(Path(self.temp.name) / 'missing'))
        result = subprocess.run(
            [sys.executable, '-c',
             "import app; c=app.app.test_client(); "
             "assert c.get('/').status_code == 200; "
             "assert c.get('/?view=stats').status_code == 503"],
            env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_default_home_path_and_invalid_override(self):
        home = Path(self.temp.name) / 'home'
        home.mkdir()
        replace_password(home / '.dashboard_password', 'home-password')
        with patch.dict(os.environ, {'HOME': str(home)}, clear=False):
            with patch.dict(os.environ, {'DASHBOARD_PASSWORD_FILE': ''}):
                self.assertEqual(self.client.get('/?view=stats', headers=authorization('home-password')).status_code, 503)
            with patch.dict(os.environ, clear=False):
                del os.environ['DASHBOARD_PASSWORD_FILE']
                self.assertEqual(self.client.get('/?view=stats', headers=authorization('home-password')).status_code, 200)
                self.assertEqual(self.client.get('/?view=stats', headers=authorization('test-secret')).status_code, 401)

    def test_rotation_and_atomic_failure(self):
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        with patch('dashboard_auth_v1.__main__.os.replace', side_effect=OSError('failure')):
            with self.assertRaises(OSError):
                replace_password(self.path, 'new-secret')
        self.assertEqual(self.client.get('/?view=stats', headers=authorization('test-secret')).status_code, 200)
        replace_password(self.path, 'new-secret')
        self.assertEqual(self.client.get('/?view=stats', headers=authorization('test-secret')).status_code, 401)
        self.assertEqual(self.client.get('/?view=stats', headers=authorization('new-secret')).status_code, 200)

    def test_invalid_credentials_and_parameter_bounds(self):
        for header in ('Basic !!', 'Bearer abc', 'Basic Og=='):
            self.assertEqual(self.client.get('/?view=stats', headers={'Authorization': header}).status_code, 401)
        for record in ('', 'pbkdf2-sha256-v1$9999999$' + '00' * 16 + '$' + '00' * 32):
            with self.assertRaises(auth.ConfigurationError):
                auth.parse_hash(record)


if __name__ == '__main__':
    unittest.main()
