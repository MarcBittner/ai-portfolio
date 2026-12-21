import django
from django.core.wsgi import get_wsgi_application

django.setup()

from travel_adjudication import service  # noqa: E402

service.bootstrap()
application = get_wsgi_application()
