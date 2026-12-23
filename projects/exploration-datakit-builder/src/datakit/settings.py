import os
from pathlib import Path

WEB_DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))

SECRET_KEY = os.environ.get("SECRET_KEY", "public-demo-no-sessions")
DEBUG = False
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["datakit.apps.DatakitConfig"]
# No sessions, cookies or accounts, so there is nothing for CSRF protection to protect.
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "whitenoise.middleware.WhiteNoiseMiddleware"]
ROOT_URLCONF = "datakit.urls"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                         "NAME": os.environ.get("DATAKIT_DB", "/tmp/datakit.sqlite3"),
                         "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 20}}}
USE_TZ = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 200_000
WHITENOISE_ROOT = WEB_DIST if WEB_DIST.is_dir() else None
WHITENOISE_INDEX_FILE = True
