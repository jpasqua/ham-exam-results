"""Version 1 dashboard authentication, independent of any WSGI framework."""
import base64
import binascii
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

__version__ = "0.1.0"

ITERATIONS = 600_000
MIN_ITERATIONS = 600_000
MAX_ITERATIONS = 2_000_000
MAX_PASSWORD_BYTES = 1024
MAX_HASH_BYTES = 512
FORMAT = 'pbkdf2-sha256-v1'
_PATTERN = re.compile(r'pbkdf2-sha256-v1\$(\d{1,7})\$([0-9a-f]{32})\$([0-9a-f]{64})\Z')


class ConfigurationError(ValueError):
    """The password file cannot be used."""


def make_hash(password):
    password = password.encode('utf-8')
    if not password or len(password) > MAX_PASSWORD_BYTES:
        raise ValueError('Password must be between 1 and 1024 UTF-8 bytes.')
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password, salt, ITERATIONS)
    return f'{FORMAT}${ITERATIONS}${salt.hex()}${digest.hex()}'


def parse_hash(record):
    match = _PATTERN.fullmatch(record)
    if not match:
        raise ConfigurationError('Invalid password hash.')
    iterations = int(match[1])
    if not MIN_ITERATIONS <= iterations <= MAX_ITERATIONS:
        raise ConfigurationError('Unsupported password hash parameters.')
    return iterations, bytes.fromhex(match[2]), bytes.fromhex(match[3])


def verify_password(record, password):
    iterations, salt, expected = parse_hash(record)
    password = password.encode('utf-8')
    if not password or len(password) > MAX_PASSWORD_BYTES:
        return False
    candidate = hashlib.pbkdf2_hmac('sha256', password, salt, iterations)
    return hmac.compare_digest(candidate, expected)


def check(environ, password_file):
    """Return (status, headers, body) on denial, or None when authorized.

    The caller chooses which WSGI requests to protect and adds no-store to all
    protected responses. HTTPS must be enforced by the deployment's web server.
    """
    try:
        if not password_file:
            raise ConfigurationError('Password file is not configured.')
        with Path(password_file).open('rb') as handle:
            raw = handle.read(MAX_HASH_BYTES + 1)
        if len(raw) > MAX_HASH_BYTES:
            raise ConfigurationError('Invalid password hash.')
        record = raw.decode('ascii').strip()
        parse_hash(record)
    except (OSError, UnicodeError, ConfigurationError, ValueError):
        return ('503 Service Unavailable', [('Cache-Control', 'no-store')],
                b'Dashboard authentication is not configured.\n')

    header = environ.get('HTTP_AUTHORIZATION', '')
    password = None
    if isinstance(header, str) and len(header) <= 4096:
        try:
            scheme, encoded = header.split(None, 1)
            if scheme.lower() == 'basic':
                decoded = base64.b64decode(encoded, validate=True).decode('utf-8')
                username, separator, password = decoded.partition(':')
                if not separator or not username:
                    password = None
        except (ValueError, UnicodeError, binascii.Error):
            pass
    if password is not None and verify_password(record, password):
        return None
    return ('401 Unauthorized', [('WWW-Authenticate', 'Basic realm="Dashboard", charset="UTF-8"'),
                                 ('Cache-Control', 'no-store')], b'Login required.\n')
