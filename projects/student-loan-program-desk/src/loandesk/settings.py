import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "demo-only-key")
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "loandesk.urls"
INSTALLED_APPS = ["loandesk"]
MIDDLEWARE: list[str] = []
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DB_PATH", "/tmp/loandesk.sqlite3"),
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 20},
    }
}
WEB_DIST = Path(os.environ.get("WEB_DIST", BASE_DIR / "web" / "dist"))
