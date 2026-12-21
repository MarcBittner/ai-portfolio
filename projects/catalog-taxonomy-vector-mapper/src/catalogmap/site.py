"""Minimal Django project in one module: four JSON endpoints, one static page, no database."""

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

from . import evaluate, llm, taxonomy  # noqa: E402
from .data import COLUMNS, SAMPLES, TAXONOMY, parse_csv, sample_csv  # noqa: E402
from .pipeline import run  # noqa: E402

STATIC = Path(__file__).parent / "static"
MAX_ROWS = 40


def visitor(request) -> str:
    fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (fwd.split(",")[0].strip() or request.META.get("REMOTE_ADDR", ""))[:64]


@require_GET
def health(_request):
    return JsonResponse({"ok": True, "model": llm.enabled()})


@require_GET
def index(_request):
    return FileResponse(open(STATIC / "index.html", "rb"), content_type="text/html; charset=utf-8")


@require_GET
def samples(_request):
    return JsonResponse({"samples": [{"key": k, "label": v, "csv": sample_csv(k)} for k, v in SAMPLES.items()],
                         "columns": COLUMNS, "taxonomy": TAXONOMY, "model": llm.enabled()})


@csrf_exempt
@require_POST
def run_view(request):
    try:
        body = json.loads(request.body or b"{}")
        text = str(body.get("csv", ""))
    except (ValueError, TypeError):
        return HttpResponseBadRequest("bad json")
    if not text.strip():
        return HttpResponseBadRequest("empty feed")
    rows = parse_csv(text)
    if not rows or len(rows) > MAX_ROWS or "id" not in text.splitlines()[0]:
        return HttpResponseBadRequest(f"feed needs a header row with the standard columns and at most {MAX_ROWS} rows")
    return JsonResponse(run(text, use_model=bool(body.get("ai")), visitor=visitor(request)))


@require_GET
def map_view(request):
    q = request.GET.get("q", "").strip()[:200]
    if not q:
        return HttpResponseBadRequest("q is required")
    hits = taxonomy.shared_search(taxonomy.query_text(q), 5)
    return JsonResponse({"query": q, "hits": hits, "confident": taxonomy.confident(hits), "categories": len(TAXONOMY)})


@require_GET
def eval_view(_request):
    return JsonResponse({"gate": evaluate.gate_eval(), "category": evaluate.category_eval(), "pipeline": evaluate.pipeline_eval()})


@require_GET
def not_found_head(_request):
    return HttpResponse(status=204)


urlpatterns = [path("", index), path("health", health), path("api/samples", samples), path("api/run", run_view),
               path("api/eval", eval_view), path("api/map", map_view), path("favicon.ico", not_found_head)]

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
