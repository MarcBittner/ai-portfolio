"""Minimal Django project in one module: JSON endpoints and one static page, no database."""

from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings

if not settings.configured:
    settings.configure(DEBUG=False, SECRET_KEY="demo-no-sessions", ROOT_URLCONF=__name__, ALLOWED_HOSTS=["*"],
                       USE_TZ=True, INSTALLED_APPS=[], MIDDLEWARE=[])

from django.http import FileResponse, HttpResponse, HttpResponseBadRequest, JsonResponse  # noqa: E402
from django.urls import path  # noqa: E402
from django.views.decorators.csrf import csrf_exempt  # noqa: E402
from django.views.decorators.http import require_GET, require_POST  # noqa: E402

from . import evaluate, llm  # noqa: E402
from .data import CATEGORIES, MERCHANTS, SCENARIOS  # noqa: E402
from .pipeline import run, run_batch  # noqa: E402

STATIC = Path(__file__).parent / "static"


def visitor(request) -> str:
    fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (fwd.split(",")[0].strip() or request.META.get("REMOTE_ADDR", ""))[:64]


def body(request) -> dict:
    try:
        return json.loads(request.body or b"{}")
    except (ValueError, TypeError):
        return {}


@require_GET
def health(_request):
    return JsonResponse({"ok": True, "model": llm.enabled()})


@require_GET
def index(_request):
    return FileResponse(open(STATIC / "index.html", "rb"), content_type="text/html; charset=utf-8")


@require_GET
def meta(_request):
    return JsonResponse({"merchants": [{"id": k, "name": v["name"], "declared": CATEGORIES[v["declared"]][0]} for k, v in MERCHANTS.items()],
                         "scenarios": SCENARIOS, "model": llm.enabled()})


@csrf_exempt
@require_POST
def run_view(request):
    b = body(request)
    if b.get("merchant") not in MERCHANTS or b.get("scenario", "normal") not in SCENARIOS:
        return HttpResponseBadRequest("unknown merchant or scenario")
    return JsonResponse(run(b["merchant"], b.get("scenario", "normal"), bool(b.get("ai")), visitor=visitor(request)))


@csrf_exempt
@require_POST
def batch_view(request):
    b = body(request)
    if b.get("scenario", "normal") not in SCENARIOS:
        return HttpResponseBadRequest("unknown scenario")
    return JsonResponse(run_batch(b.get("scenario", "normal"), bool(b.get("ai")), visitor(request)))


@require_GET
def eval_view(_request):
    return JsonResponse(evaluate.run_all())


@require_GET
def no_content(_request):
    return HttpResponse(status=204)


urlpatterns = [path("", index), path("health", health), path("api/meta", meta), path("api/run", run_view), path("api/batch", batch_view),
               path("api/eval", eval_view), path("favicon.ico", no_content)]

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
