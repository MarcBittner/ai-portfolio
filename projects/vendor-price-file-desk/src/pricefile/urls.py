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


def not_found(request: HttpRequest, exception: Exception) -> HttpResponse:
    return HttpResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        "<title>Vendor price file desk</title><body style=\"font:16px/1.5 system-ui;padding:24px\">"
        '<p>There is no page at this address.</p><p><a href="/">Open the vendor price file desk</a></p>', status=404)


handler404 = not_found
urlpatterns = [
    path("health", health),
    path("api/", api.urls),
    path("", page),
    re_path(r"^(?P<name>(?:assets/)?[\w.-]+)$", page),
]
