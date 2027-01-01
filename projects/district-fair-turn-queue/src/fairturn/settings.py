import os

from psycopg.conninfo import conninfo_to_dict

_db = conninfo_to_dict(os.environ.get("APP_DATABASE_URL", ""))

SECRET_KEY = os.environ["FAIRTURN_SECRET"]
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "fairturn.urls"
WSGI_APPLICATION = "fairturn.wsgi.application"
# graphene_django is not listed: only the web needs it, and listing it loads it into every worker.
INSTALLED_APPS = ["fairturn"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "fairturn.access.CloseByDefault"]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _db.get("dbname", ""),
        "USER": _db.get("user", ""),
        "PASSWORD": _db.get("password", ""),
        "HOST": _db.get("host", ""),
        "PORT": _db.get("port", ""),
        # Connections are reused on purpose: the district must not survive on one.
        "CONN_MAX_AGE": None,
    }
}
USE_TZ = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 16_000
GRAPHENE = {"SCHEMA": "fairturn.graph.schema"}
LOGGING = {"version": 1, "disable_existing_loggers": False,
           "loggers": {"django.request": {"level": "CRITICAL"}, "graphql": {"level": "CRITICAL"}}}
