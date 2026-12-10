import os

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "demo-only-no-sessions-or-signed-data")
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "heatquote.urls"
INSTALLED_APPS = ["heatquote"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.middleware.common.CommonMiddleware"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": os.environ.get("DB_PATH", "/tmp/heatquote.db"), "OPTIONS": {"timeout": 10}}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "America/Los_Angeles"
DATA_UPLOAD_MAX_MEMORY_SIZE = 32_000
