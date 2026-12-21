"""Django settings: Django + DRF API, PostgreSQL when DATABASE_URL is set (SQLite fallback for local tests)."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

BASE_DIR = Path(__file__).resolve().parents[2]

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "legal-plan-enrollment-portal-demo-key")
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "legalplan.urls"
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "legalplan.apps.LegalPlanConfig",
]
MIDDLEWARE: list[str] = []
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "UNAUTHENTICATED_USER": None,
}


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
    path = os.environ.get("LEGALPLAN_SQLITE") or os.path.join(tempfile.gettempdir(), "legalplan.sqlite3")
    return {"ENGINE": "django.db.backends.sqlite3", "NAME": path}


DATABASES = {"default": _database()}

# Vite build output; the image copies web/dist here.
WEB_DIST = Path(os.environ.get("WEB_DIST", BASE_DIR / "web" / "dist"))
CONNECTOR_URL = os.environ.get("CONNECTOR_URL", "http://127.0.0.1:8090").rstrip("/")
LLM_GATEWAY_URL = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
WEBHOOK_SECRET = os.environ.get("LEGALPLAN_WEBHOOK_SECRET", "demo-webhook-secret-local")
BUILD_INFO_FILE = Path(os.environ.get("BUILD_INFO_FILE", BASE_DIR / "build-info.json"))
