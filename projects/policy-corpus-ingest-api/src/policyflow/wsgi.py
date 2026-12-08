import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "policyflow.settings")

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()

from .store import init_db  # noqa: E402

init_db()
