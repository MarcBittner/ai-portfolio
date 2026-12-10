import os
from pathlib import Path

import dj_database_url

BASE = Path(__file__).resolve().parent
# No sessions, cookies or signed data in this demo, so a per-process key is enough.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or os.urandom(32).hex()
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "rxdesk.urls"
INSTALLED_APPS = ["rxdesk"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.middleware.common.CommonMiddleware"]
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATABASES = {"default": dj_database_url.parse(os.environ.get("DATABASE_URL", "sqlite:////tmp/rxdesk.sqlite3"))}
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    DATABASES["default"]["OPTIONS"] = {"timeout": 20, "transaction_mode": "IMMEDIATE"}
WEB_DIST = Path(os.environ.get("WEB_DIST", BASE.parent.parent / "web" / "dist"))
