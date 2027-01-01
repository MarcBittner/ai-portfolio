import json
import secrets
from functools import lru_cache
from pathlib import Path

from django.db import connection
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from graphene_django.views import GraphQLView

from . import audit, limits, pricing
from .cleanup import forget
from .db import district_tx
from .models import Application, Run
from .names import NUMBERS
from .queues import PENDING, SETTINGS, redis
from .tasks import TEXT_SERVICE_SECONDS

STATIC = Path(__file__).with_name("static")
TYPES = {"app.js": "text/javascript", "style.css": "text/css"}
LINE_LIMIT = 6


@lru_cache
def _file(name):
    return (STATIC / name).read_bytes()


def home(request):
    return HttpResponse(_file("index.html"), content_type="text/html; charset=utf-8")


def static(request, name):
    if name not in TYPES:
        raise Http404
    return HttpResponse(_file(name), content_type=f"{TYPES[name]}; charset=utf-8")


def health(request):
    redis().ping()
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"ok": True})


def info(request):
    return JsonResponse({"text_service_seconds": TEXT_SERVICE_SECONDS})


def _body(request):
    try:
        found = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def _error(status, words):
    return JsonResponse({"error": words}, status=status)


@csrf_exempt
def runs(request):
    if request.method != "POST":
        return _error(405, "Send POST to start a run.")
    setting = _body(request).get("setting")
    if setting not in SETTINGS:
        return _error(422, "Choose one line or a fair turn.")
    if redis().llen(PENDING) >= LINE_LIMIT:
        return _error(409, "Too many visitors are waiting. Try again in a minute.")
    made = Run.objects.create(token=secrets.token_urlsafe(18), setting=setting)
    redis().lpush(PENDING, made.id)
    return JsonResponse({"run": made.token}, status=202)


def _find(token):
    return Run.objects.filter(token=token[:64]).first()


def run(request, token):
    found = _find(token)
    if found is None:
        return _error(404, "That run is gone. Runs are removed after an hour.")
    state = {"status": found.status, "setting": found.setting}
    if found.status == "waiting":
        # The line is pushed on the left and taken from the right.
        line = [int(item) for item in redis().lrange(PENDING, 0, -1)][::-1]
        ahead = line.index(found.id) if found.id in line else 0
        now = redis().get("runs:now")
        state["ahead"] = ahead + (1 if now and int(now) != found.id else 0)
    elif found.status == "running":
        state["confirmed"], state["received"] = _progress(found.id)
    elif found.status == "done":
        state["result"] = found.result
    return JsonResponse(state)


def _progress(run_id):
    confirmed = received = 0
    for number in NUMBERS:
        with district_tx(number):
            rows = Application.objects.filter(run_id=run_id)
            received += rows.count()
            confirmed += rows.filter(confirmed_at__isnull=False).count()
    return confirmed, received


def _results(request):
    """The newest finished run of each setting among those the visitor names."""
    found = {}
    for token in request.GET.get("runs", "").split(",")[:4]:
        one = _find(token) if token else None
        if one and one.status == "done":
            found[one.setting] = one.result
    return found.get("fair"), found.get("one_line")


def audit_json(request):
    return JsonResponse({"findings": audit.findings(*_results(request)), "price": pricing.summary()})


def audit_file(request):
    response = HttpResponse(audit.markdown(*_results(request)), content_type="text/markdown; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="enrollment-audit.md"'
    return response


@csrf_exempt
def reset(request):
    """Removes the visitor's own finished runs; nobody else's."""
    if request.method != "POST":
        return _error(405, "Send POST to reset.")
    tokens = _body(request).get("runs")
    for token in tokens[:4] if isinstance(tokens, list) else []:
        one = _find(str(token))
        if one and one.status in ("done", "failed"):
            forget(one.id)
    return JsonResponse({"ok": True})


class DistrictGraphQL(GraphQLView):
    def dispatch(self, request, *args, **kwargs):
        claims = request.claims
        if not limits.take(claims["r"], claims["d"]):
            response = JsonResponse({"errors": [{"message": limits.BUSY}]}, status=429)
            response["Retry-After"] = str(limits.RETRY_AFTER_SECONDS)
            return response
        with district_tx(claims["d"], claims["s"]):
            return super().dispatch(request, *args, **kwargs)


graphql = csrf_exempt(DistrictGraphQL.as_view(graphiql=False))
