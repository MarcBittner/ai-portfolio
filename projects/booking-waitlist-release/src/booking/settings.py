import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "static"
DB_PATH = os.environ.get("DB_PATH", "/tmp/booking.sqlite3")

SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(48)
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "booking.urls"
INSTALLED_APPS = ["booking"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DB_PATH,
        # IMMEDIATE takes the write lock at BEGIN, so the seat check and the insert cannot interleave.
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 10},
        "TEST": {"NAME": DB_PATH + ".test"},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
USE_TZ = True
WHITENOISE_ROOT = WEB_DIR if WEB_DIR.is_dir() else None
DATA_UPLOAD_MAX_MEMORY_SIZE = 10_000
