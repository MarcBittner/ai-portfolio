from . import boot

boot.setup()

from django.core.asgi import get_asgi_application  # noqa: E402

app = get_asgi_application()
