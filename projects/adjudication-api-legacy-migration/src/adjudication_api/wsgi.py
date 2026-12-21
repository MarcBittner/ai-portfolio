import django
from django.core.wsgi import get_wsgi_application

django.setup()

from adjudication_api import service  # noqa: E402

service.bootstrap()
application = get_wsgi_application()
