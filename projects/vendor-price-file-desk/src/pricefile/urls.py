from django.conf import settings
from django.db import connection
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, JsonResponse
from django.urls import path, re_path

from .api import api


def health(request: HttpRequest) -> JsonResponse:
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


def page(request: HttpRequest, name: str = "") -> HttpResponse | FileResponse:
    root = settings.WEB_DIST.resolve()
    file = (root / (name or "index.html")).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        raise Http404
    r = FileResponse(file.open("rb"))
    r["Cache-Control"] = "public, max-age=31536000, immutable" if name.startswith("assets/") else "no-cache"
    return r


urlpatterns = [
    path("health", health),
    path("api/", api.urls),
    path("", page),
    re_path(r"^(?P<name>(?:assets/)?[\w.-]+)$", page),
]
