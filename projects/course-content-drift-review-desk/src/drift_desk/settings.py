import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("SECRET_KEY", "demo-only-not-a-secret")
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "drift_desk.urls"
WSGI_APPLICATION = "drift_desk.wsgi.application"
INSTALLED_APPS = ["django.contrib.contenttypes", "graphene_django", "desk"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DB_PATH", "/tmp/drift-desk.sqlite3"),
        "OPTIONS": {"timeout": 20},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
GRAPHENE = {"SCHEMA": "desk.schema.schema"}
STATIC_URL = "/static/"
_static = os.environ.get("STATIC_DIR", str(BASE_DIR.parent / "frontend" / "dist"))
WHITENOISE_ROOT = _static if Path(_static).is_dir() else None
WHITENOISE_INDEX_FILE = True
LLM_GATEWAY_URL = os.environ.get("LLM_GATEWAY_URL", "https://llm-gateway.demo.tanglement.ai")
DESK_EAGER = os.environ.get("DESK_EAGER") == "1"
