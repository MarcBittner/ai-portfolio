from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.urls import include, path

STATIC = Path(__file__).resolve().parent / "static"


def index(_request):
    return HttpResponse((STATIC / "index.html").read_bytes(), content_type="text/html")


def health(_request):
    return JsonResponse({"ok": True})


urlpatterns = [
    path("", index),
    path("health", health),
    path("api/", include("cycle_desk.ledger.urls")),
]
