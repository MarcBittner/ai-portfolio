SECRET_KEY = "unused-no-sessions-or-signing"
DEBUG = False
ALLOWED_HOSTS = ["*"]
ROOT_URLCONF = "partnercfg.urls"
INSTALLED_APPS: list[str] = []
# No CSRF middleware: the API has no cookies or accounts to forge a request with.
MIDDLEWARE = ["django.middleware.common.CommonMiddleware"]
DATABASES: dict = {}
USE_TZ = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 100_000
