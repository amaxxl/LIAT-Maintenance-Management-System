"""Public demonstration settings; no credentials are stored in the repository.

Use DJANGO_SETTINGS_MODULE=liat_pythonanywhere_settings in the verified WSGI
configuration. Keep the existing private secret file outside the repository.
"""
import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from liat_settings import *

DEBUG = False
ALLOWED_HOSTS = ['liat.pythonanywhere.com']
CSRF_TRUSTED_ORIGINS = ['https://liat.pythonanywhere.com']
_secret_file = Path.home() / '.liat_secret'
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY') or (_secret_file.read_text().strip() if _secret_file.is_file() else '')
if len(SECRET_KEY) < 50 or SECRET_KEY == 'development-only-change-this-secret':
    raise ImproperlyConfigured('Set a strong private deployment secret before starting.')
STATIC_URL = '/static/'
STATIC_ROOT = Path.home() / 'liat_static'
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = 'Lax'
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
# Enable Force HTTPS in PythonAnywhere; verify proxy HTTPS detection before
# enabling Django's redirect to avoid a redirect loop.
SECURE_HSTS_SECONDS = 3600
