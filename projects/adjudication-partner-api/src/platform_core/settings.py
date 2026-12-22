import os
from urllib.parse import unquote, urlsplit

SECRET_KEY = "demo-only-not-a-secret"
DEBUG = False
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["platform_core"]
ROOT_URLCONF = "platform_core.urls"
MIDDLEWARE: list[str] = []
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

_url = urlsplit(os.environ.get("DATABASE_URL", "postgresql://app@%2Ftmp/adjudication"))
_userinfo, _, _hostport = _url.netloc.rpartition("@")
_user, _, _password = _userinfo.partition(":")
_host, _, _port = _hostport.partition(":")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _url.path.lstrip("/"),
        "USER": unquote(_user),
        "PASSWORD": unquote(_password),
        "HOST": unquote(_host),
        "PORT": _port,
        "CONN_MAX_AGE": 60,
    }
}
