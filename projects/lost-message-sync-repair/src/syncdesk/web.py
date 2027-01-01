"""The Django side: the page, its few routes and the two webhook addresses."""

import json
import re
from pathlib import Path

import django
from django.conf import settings
from django.core.handlers.wsgi import WSGIHandler
from django.http import HttpResponse, JsonResponse
from django.urls import path

from . import mapping
from .clients import Unreachable, call
from .connector import SIGNATURE_HEADERS, Refused

WEB = Path(__file__).parent / "web"
DEMO = None


def asset(name, content_type):
    def view(request):
        response = HttpResponse((WEB / name).read_bytes(), content_type=f"{content_type}; charset=utf-8")
        response["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors *"
        return response
    return view


def health(request):
    try:
        for url in DEMO.urls.values():
            call("GET", f"{url}/health")
    except Unreachable:
        return JsonResponse({"ok": False}, status=424)
    return JsonResponse({"ok": True})


def view_state(visit, job):
    """Both sides of one job, read now, with the log and what waits for a person."""
    connector, record = DEMO.connector, DEMO.visit(visit)
    jobs = connector.jobs(visit)
    if job not in {j["key"] for j in jobs}:
        raise Refused(422, "There is no such job.")
    try:
        item, ticket = connector.read(visit, job)
        tracker, old = mapping.from_item(item), mapping.from_ticket(ticket)
    except Unreachable:
        tracker = old = None
    rows = [{"field": name, "label": label, "tracker": tracker[name], "old": old[name],
             "old_raw": mapping.old_wording(name, old[name]), "same": tracker[name] == old[name]}
            for name, label in mapping.LABELS.items()] if tracker else []
    return {
        "jobs": jobs,
        "job": {"key": job, "ref": connector.ref(visit, job), "rows": rows,
                "same": all(r["same"] for r in rows) if tracker else None,
                "waiting": connector.held(visit, job)},
        "held": sorted({h["job"] for h in connector.held(visit)}),
        "log": connector.lines(visit),
        "compare": record["compare"],
    }


def api(action):
    def view(request):
        visit = request.headers.get("X-Visit", "")
        if not re.fullmatch(r"[a-z0-9]{16,32}", visit):
            return JsonResponse({"error": "This request carries no visit id."}, status=400)
        if request.method != ("GET" if action == "state" else "POST"):
            return JsonResponse({"error": "Wrong method."}, status=405)
        try:
            body = json.loads(request.body or "{}") if action != "state" else {"job": request.GET.get("job")}
            job = str(body.get("job") or "OT-101")
            record = DEMO.visit(visit)
            with DEMO.busy, record["lock"]:
                if action == "reset":
                    DEMO.reset(visit)
                else:
                    if not DEMO.connector.item_id(visit, job):
                        raise Refused(422, "There is no such job.")
                    if action == "change":
                        record["compare"] = None
                        DEMO.change(visit, job, body.get("field"), body.get("value"), body.get("fault"))
                    elif action == "compare":
                        record["compare"] = DEMO.connector.compare(visit)
                        DEMO.drain(visit)
                    elif action == "decide":
                        field, keep = body.get("field"), body.get("keep")
                        if keep not in ("tracker", "old") or field not in mapping.LABELS:
                            raise Refused(422, "Pick which side to keep.")
                        record["compare"] = None
                        DEMO.connector.decide(visit, job, field, keep, body.get("tracker"), body.get("old"))
                        DEMO.drain(visit)
                return JsonResponse(view_state(visit, job))
        except Refused as err:
            return JsonResponse({"error": str(err)}, status=err.status)
        except (ValueError, AttributeError, TypeError):
            return JsonResponse({"error": "The request could not be read."}, status=422)
    return view


def hook(request, side, visit):
    if request.method != "POST" or side not in SIGNATURE_HEADERS:
        return HttpResponse(status=404)
    # The raw bytes: a signature over re-written JSON would not match.
    signature = request.headers.get(SIGNATURE_HEADERS[side], "")
    return HttpResponse(status=DEMO.connector.receive(visit, side, request.body, signature))


urlpatterns = [
    path("", asset("index.html", "text/html")),
    path("app.js", asset("app.js", "text/javascript")),
    path("style.css", asset("style.css", "text/css")),
    path("health", health),
    *[path(f"api/{name}", api(name)) for name in ("state", "change", "compare", "decide", "reset")],
    path("hooks/<str:side>/<str:visit>", hook),
]


def application(demo):
    global DEMO
    DEMO = demo
    if not settings.configured:
        settings.configure(ROOT_URLCONF=__name__, ALLOWED_HOSTS=["*"], DEBUG=False, SECRET_KEY="unused",
                           DATA_UPLOAD_MAX_MEMORY_SIZE=16384, MIDDLEWARE=[])
        django.setup()
    return WSGIHandler()
