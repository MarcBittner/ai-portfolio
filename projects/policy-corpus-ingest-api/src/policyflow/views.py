from __future__ import annotations

import json
import os
from pathlib import Path

from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import ask as ask_mod
from . import enrich as enrich_mod
from . import search as search_mod
from . import store
from .models import Document
from .sources import SOURCES

STATIC = Path(__file__).parent / "static"


def _visitor(request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


def _body(request) -> dict:
    try:
        return json.loads(request.body or b"{}")
    except ValueError:
        return {}


@require_GET
def health(request):
    return JsonResponse({"ok": True, "docs": Document.objects.count()})


@require_GET
def index(request):
    return HttpResponse((STATIC / "index.html").read_text(encoding="utf-8"),
                        content_type="text/html; charset=utf-8")


@require_GET
def sources(request):
    return JsonResponse({"sources": [{"id": k, "label": v["label"], "format": v["format"],
                                      "raw": v["body"]} for k, v in SOURCES.items()]})


@csrf_exempt
@require_POST
def ingest(request):
    sid = _body(request).get("source")
    if sid not in SOURCES:
        return JsonResponse({"error": "unknown source"}, status=400)
    return JsonResponse(store.ingest(sid))


@csrf_exempt
@require_POST
def enrich_doc(request, doc_id: int):
    d = Document.objects.filter(pk=doc_id).first()
    if not d:
        raise Http404
    if not d.enrichment or _body(request).get("force"):
        d.enrichment = json.dumps(enrich_mod.enrich(
            {"title": d.title, "body": d.body, "issuer": d.issuer, "number": d.number},
            visitor=_visitor(request)), ensure_ascii=False)
        d.save(update_fields=["enrichment"])
        store.index(d)
    return JsonResponse(store.as_dict(d, full=True))


@require_GET
def docs(request):
    return JsonResponse({"docs": [store.as_dict(d) for d in Document.objects.order_by("id")]})


@require_GET
def doc(request, doc_id: int):
    d = Document.objects.filter(pk=doc_id).first()
    if not d:
        raise Http404
    return JsonResponse(store.as_dict(d, full=True))


@require_GET
def search_view(request):
    return JsonResponse(search_mod.search(request.GET.get("q", ""), request.GET.get("topic", "")))


@csrf_exempt
@require_POST
def ask_view(request):
    q = str(_body(request).get("question", "")).strip()
    if not q:
        return JsonResponse({"error": "question required"}, status=400)
    return JsonResponse(ask_mod.ask(q, visitor=_visitor(request)))


@require_GET
def infra(request):
    base = Path(os.environ.get("INFRA_DIR", Path(__file__).parents[2] / "infra"))
    f = base / "main.tf"
    if not f.exists():
        raise Http404
    return HttpResponse(f.read_text(encoding="utf-8"), content_type="text/plain; charset=utf-8")


@csrf_exempt
@require_POST
def reset_view(request):
    store.reset()
    return JsonResponse({"ok": True})
