from __future__ import annotations

import json
import os
from pathlib import Path

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "guideagent.settings")
django.setup()

from django.core.wsgi import get_wsgi_application  # noqa: E402
from django.http import HttpResponse, JsonResponse  # noqa: E402
from django.urls import path  # noqa: E402
from django.views.decorators.http import require_GET, require_POST  # noqa: E402

from . import agent, listing, llm  # noqa: E402
from .evaluate import evaluate  # noqa: E402
from .guides import GUIDES, fill, understand  # noqa: E402
from .product import VERSIONS  # noqa: E402

PAGE = (Path(__file__).parent / "static" / "index.html").read_text()


@require_GET
def index(request):
    return HttpResponse(PAGE)


@require_GET
def health(request):
    return JsonResponse({"ok": True})


@require_GET
def catalog(request):
    guides = []
    for g in GUIDES.values():
        _, values = understand(g.ask)
        guides.append({"slug": g.slug, "title": g.title, "ask": g.ask, "steps": [f"{s.action} “{fill(s.label, values)}”" for s in g.steps]})
    return JsonResponse({"guides": guides, "versions": VERSIONS, "model_configured": llm.configured()})


@require_POST
def run(request):
    try:
        body = json.loads(request.body or b"{}")
        ask = str(body.get("request", ""))
        version = str(body.get("version", "captured"))
        mode = str(body.get("mode", "assistant"))
        if version not in VERSIONS or mode not in agent.MODES:
            raise ValueError("unknown version or mode")
    except (ValueError, AttributeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    understood = understand(ask)
    if not understood:
        return JsonResponse({"outcome": "no_guide", "reason": "No captured guide covers that, so the assistant does nothing.", "log": [], "facts": []})
    guide, values = understood
    visitor = request.headers.get("x-forwarded-for", request.META.get("REMOTE_ADDR", "")).split(",")[0].strip()
    return JsonResponse(
        agent.run(guide, values, version, mode=mode, approve=bool(body.get("approve")), use_model=bool(body.get("use_model")), visitor=visitor)
    )


@require_GET
def eval_view(request):
    return JsonResponse(evaluate())


@require_GET
def performance(request):
    return JsonResponse(listing.compare())


urlpatterns = [
    path("", index),
    path("health", health),
    path("api/catalog", catalog),
    path("api/run", run),
    path("api/eval", eval_view),
    path("api/performance", performance),
]

listing.seed()
application = get_wsgi_application()
