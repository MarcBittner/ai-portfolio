import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

BASE = Path(__file__).resolve().parents[2]

url = urlsplit(os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/app"))
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": url.path.lstrip("/") or "postgres",
        "USER": unquote(url.username or ""),
        "PASSWORD": unquote(url.password or ""),
        "HOST": parse_qs(url.query).get("host", [url.hostname or ""])[0],
        "PORT": str(url.port or ""),
        "CONN_MAX_AGE": 60,
    }
}

# The demo has no sessions, cookies or sign-in, so the key signs nothing.
SECRET_KEY = os.environ.get("SECRET_KEY", "demo-only")
DEBUG = False
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["sleepprogram.program"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "sleepprogram.program.telemetry.OperationLog",
]
ROOT_URLCONF = "sleepprogram.urls"
WSGI_APPLICATION = "sleepprogram.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024

web = Path(os.environ.get("WEB_DIST", BASE / "web" / "out"))
WHITENOISE_ROOT = web if web.is_dir() else None
WHITENOISE_INDEX_FILE = True
