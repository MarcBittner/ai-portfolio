import os
import secrets
import tempfile

SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(32)
DEBUG = False
ALLOWED_HOSTS = ["*"]  # no sessions, links or mail are built from the Host header
ROOT_URLCONF = "screendesk.urls"
INSTALLED_APPS = ["rest_framework", "screendesk"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware"]
DB = os.environ.get("DESK_DB") or os.path.join(tempfile.mkdtemp(prefix="desk-"), "desk.sqlite3")
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DB}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
USE_TZ = True
USE_I18N = False  # the image carries no translation files
DATA_UPLOAD_MAX_MEMORY_SIZE = 20_000
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
}
