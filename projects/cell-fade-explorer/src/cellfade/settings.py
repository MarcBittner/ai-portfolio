import os
from pathlib import Path

SECRET_KEY = os.environ.get("SECRET_KEY", "demo-only-no-sessions-or-signing")
DEBUG = False
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["cellfade", "graphene_django"]
MIDDLEWARE = ["whitenoise.middleware.WhiteNoiseMiddleware", "django.middleware.common.CommonMiddleware"]
ROOT_URLCONF = "cellfade.urls"
WSGI_APPLICATION = "cellfade.wsgi.application"
DB_PATH = os.environ.get("DB_PATH", "/tmp/cellfade.sqlite3")
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DB_PATH}}
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
USE_TZ = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 20_000
WHITENOISE_ROOT = os.environ.get("WEB_DIST", str(Path(__file__).resolve().parents[2] / "web" / "dist"))
WHITENOISE_INDEX_FILE = True
