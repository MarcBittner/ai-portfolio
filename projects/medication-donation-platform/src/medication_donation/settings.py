import os
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

SECRET_KEY = "demo-only-not-a-secret"
DEBUG = False
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["medication_donation"]
ROOT_URLCONF = "medication_donation.urls"
MIDDLEWARE: list[str] = []
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
APP_DIR = Path(__file__).resolve().parent


def _database() -> dict:
    url = os.environ.get("DATABASE_URL", "")
    if url.startswith(("postgres://", "postgresql://")):
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parts.path.lstrip("/"),
            "USER": unquote(parts.username or ""),
            "PASSWORD": unquote(parts.password or ""),
            "HOST": query.get("host", [""])[0] or parts.hostname or "",
            "PORT": str(parts.port or query.get("port", [""])[0] or ""),
        }
    path = os.environ.get("DONATION_SQLITE") or str(Path(tempfile.gettempdir()) / "medication_donation.sqlite3")
    return {"ENGINE": "django.db.backends.sqlite3", "NAME": path}


DATABASES = {"default": _database()}
