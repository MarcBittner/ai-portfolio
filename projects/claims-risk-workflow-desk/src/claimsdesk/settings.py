"""Django settings configured in code: no database, no sessions, API-only JSON."""

from __future__ import annotations

import os
from pathlib import Path

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "claims-risk-workflow-desk-demo-key")
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "claimsdesk.urls"
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "rest_framework"]
MIDDLEWARE: list[str] = []
DATABASES: dict = {}
USE_TZ = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "UNAUTHENTICATED_USER": None,
}

STATIC_SITE_DIR = Path(os.environ.get("STATIC_SITE_DIR", Path(__file__).resolve().parents[3] / "frontend" / "out"))
