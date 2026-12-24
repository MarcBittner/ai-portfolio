import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

_db = urlparse(os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/app"))
_host = parse_qs(_db.query).get("host", [_db.hostname or ""])[0]

# No sessions, no sign-in and no signed values: the key protects nothing here.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "demo-without-sessions")
DEBUG = False
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["pricefile"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
]
ROOT_URLCONF = "pricefile.urls"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _db.path.lstrip("/") or "postgres",
        "USER": unquote(_db.username or ""),
        "PASSWORD": unquote(_db.password or ""),
        "HOST": _host,
        "PORT": str(_db.port or ""),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 8_000_000
WEB_DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
