"""Django JSON API plus the React page. Single process, no ORM: state is seeded or in memory."""

from __future__ import annotations

import json
import mimetypes
import time
from pathlib import Path

import django
from django.conf import settings
from django.core.wsgi import get_wsgi_application
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import ai
from .checks import METRICS, expected, forecast, series, slo, verdict
from .data import CLIENTS, SCENARIOS, SOURCES, TODAY, warehouse
from .evaluate import report

STATIC = Path(__file__).parent / "static"
AUDIT: list[dict] = []

if not settings.configured:
    settings.configure(
        ROOT_URLCONF=__name__, ALLOWED_HOSTS=["*"], DEBUG=False,
        SECRET_KEY="unused-no-sessions-no-signing",
        DATA_UPLOAD_MAX_MEMORY_SIZE=8192,
    )
    django.setup()


def _visitor(request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[-1].strip() or request.META.get("REMOTE_ADDR", "")


def _bad(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def _tenant(params) -> tuple[str, str] | None:
    client, scenario = params.get("client"), params.get("scenario")
    if client in CLIENTS and scenario in SCENARIOS:
        return client, scenario
    return None


def _graph(result: dict) -> list[dict]:
    held = set(result["held"])
    tasks = [{"task": f"load_{s}", "state": "failed_tests" if s in held else "ok"}
             for s in SOURCES]
    publish = {"fault": "held", "unexplained": "waiting_for_analyst"}.get(result["verdict"], "ok")
    return tasks + [{"task": "data_tests", "state": "failed_tests" if held else "ok"},
                    {"task": "publish_report", "state": publish}]


@require_GET
def health(request):
    return JsonResponse({"ok": True})


@require_GET
def options(request):
    return JsonResponse({"clients": CLIENTS, "scenarios": SCENARIOS, "sources": SOURCES})


@require_GET
def run(request):
    tenant = _tenant(request.GET)
    if not tenant:
        return _bad("unknown client or scenario", 404)
    db = warehouse(*tenant)
    result = verdict(db)
    charts = []
    for metric, label in METRICS.items():
        values = series(db, metric)
        charts.append({"metric": metric, "label": label, "values": values[-21:],
                       "usual": [expected(values, d) for d in range(TODAY - 20, TODAY + 1)]})
    return JsonResponse(result | {"graph": _graph(result), "charts": charts,
                                  "forecast": forecast(db, result["held"]), "slo": slo(db)})


@csrf_exempt
@require_POST
def note(request):
    body = _body(request)
    tenant, audience = _tenant(body), body.get("audience")
    if not tenant or audience not in ("client", "engineer"):
        return _bad("need client, scenario and audience (client or engineer)")
    result = verdict(warehouse(*tenant))
    return JsonResponse(ai.draft_note(result, tenant[0], audience, _visitor(request)))


@csrf_exempt
@require_POST
def ask(request):
    body = _body(request)
    tenant, question = _tenant(body), body.get("question")
    if not tenant or not isinstance(question, str) or not 3 <= len(question) <= 200:
        return _bad("need client, scenario and a question of 3 to 200 characters")
    db = warehouse(*tenant)
    held = verdict(db)["held"]
    return JsonResponse(ai.ask(db, tenant[0], question, held, _visitor(request)))


@csrf_exempt
@require_POST
def decide(request):
    body = _body(request)
    tenant, decision = _tenant(body), body.get("decision")
    if not tenant or decision not in ("approve", "reject"):
        return _bad("need client, scenario and decision (approve or reject)")
    result = verdict(warehouse(*tenant))
    entry = {"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "client": tenant[0],
             "action": result["action"], "decision": decision,
             "effect": "simulated" if decision == "approve" else "nothing changed"}
    AUDIT.append(entry | {"visitor": _visitor(request)})
    del AUDIT[:-500]
    return JsonResponse(entry)


@require_GET
def evaluation(request):
    return JsonResponse(report())


@require_GET
def page(request, name: str = "index.html"):
    target = STATIC / name
    if name != Path(name).name or not target.is_file():
        raise Http404
    kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if name == "index.html":
        return HttpResponse(target.read_bytes(), content_type="text/html; charset=utf-8")
    return FileResponse(target.open("rb"), content_type=kind)


urlpatterns = [
    path("health", health),
    path("api/options", options),
    path("api/run", run),
    path("api/note", note),
    path("api/ask", ask),
    path("api/decide", decide),
    path("api/eval", evaluation),
    path("", page),
    path("static/<str:name>", page),
]

application = get_wsgi_application()
