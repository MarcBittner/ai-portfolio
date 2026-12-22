import os

from django.core.wsgi import get_wsgi_application
from werkzeug.middleware.dispatcher import DispatcherMiddleware

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "platform_core.settings")
django_app = get_wsgi_application()

from partner_api.app import create_app  # noqa: E402
from platform_core import migration  # noqa: E402

migration.bootstrap()
application = DispatcherMiddleware(django_app, {"/partner": create_app()})
