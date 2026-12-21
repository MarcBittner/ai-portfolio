import os

import django
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "medication_donation.settings")
django.setup()

from . import service  # noqa: E402

service.bootstrap()
application = get_wsgi_application()
