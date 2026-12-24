import os
import secrets
from pathlib import Path
from urllib.parse import unquote, urlparse

BASE = Path(__file__).resolve().parents[2]
SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(32)  # nothing is signed, there is no sign-in
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "nightdesk.urls"
WSGI_APPLICATION = "nightdesk.wsgi.application"
INSTALLED_APPS = ["nightdesk"]
MIDDLEWARE = ["whitenoise.middleware.WhiteNoiseMiddleware"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 200_000

_db = urlparse(os.environ.get("DATABASE_URL", "postgres://postgres:postgres@127.0.0.1:5432/app"))
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql", "NAME": _db.path.lstrip("/") or "postgres",
    "USER": unquote(_db.username or ""), "PASSWORD": unquote(_db.password or ""),
    "HOST": _db.hostname or os.environ.get("PGHOST", ""), "PORT": _db.port or "", "CONN_MAX_AGE": 60}}

STATIC_URL = "/static/"
WEB_DIST = Path(os.environ.get("WEB_DIST", BASE / "web" / "dist"))
if WEB_DIST.is_dir():
    WHITENOISE_ROOT = WEB_DIST
    WHITENOISE_INDEX_FILE = True
