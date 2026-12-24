import json
import uuid

from django.core.exceptions import RequestDataTooBig
from django.db import connection, transaction
from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET

from . import nights, sample
from .models import Night
from .nights import Refused


def answers(fn):
    """Reads the JSON body and turns a refusal into an answer a person can read."""
    def view(request: HttpRequest, *args, **kw):
        try:
            if request.method == "POST":
                try:
                    body = json.loads(request.body or b"{}")
                except (ValueError, RecursionError, RequestDataTooBig):
                    raise Refused(422, "The request could not be read.") from None
                if not isinstance(body, dict):
                    raise Refused(422, "The request could not be read.")
            else:
                body = {}
            return JsonResponse(fn(request, body, *args, **kw))
        except Refused as e:
            return JsonResponse({"detail": e.detail, "changed": e.changed or []}, status=e.status)
    return view


def text(body: dict, key: str, limit: int = 60) -> str:
    v = body.get(key)
    if not isinstance(v, str) or not v.strip() or len(v) > limit:
        raise Refused(422, f"\"{key}\" is missing or too long.")
    return clean(v, key)


def clean(v: str, key: str) -> str:
    """PostgreSQL stores neither a zero byte nor half of a character pair."""
    if "\x00" in v or any("\ud800" <= c <= "\udfff" for c in v):
        raise Refused(422, f"\"{key}\" holds a character that cannot be stored.")
    return v.strip()


def whole(body: dict, key: str, top: int = 100_000) -> int:
    v = body.get(key)
    if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= top:
        raise Refused(422, f"\"{key}\" must be a whole number.")
    return v


def shown(night_id, **more) -> dict:
    with transaction.atomic():
        night = Night.objects.filter(id=night_id).first()
        if not night:
            raise Refused(404, "This night is no longer on the server.")
        return nights.state(night) | more


@require_GET
def health(_request):
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return JsonResponse({"status": "ok", "database": connection.vendor})


@answers
def start(request, body):
    if request.method != "POST":
        raise Refused(405, "Use POST to start a night.")
    return shown(nights.create().id, sample=sample.CSV)


@answers
def one(request, body, night_id):
    return shown(night_id, sample=sample.CSV)


@answers
def act(request, body, night_id, what):
    if request.method != "POST":
        raise Refused(405, "Use POST to change a night.")
    more = {}
    if what == "options":
        nights.work_out(night_id)
    elif what == "dispatch":
        nights.dispatch(night_id, whole(body, "plan"), text(body, "option"))
    elif what == "partner":
        nights.partner_time(night_id, text(body, "partner"), text(body, "ready"))
    elif what == "customer":
        nights.customer(night_id, text(body, "order"), text(body, "wish"))
    elif what == "orders":
        with transaction.atomic():
            nights.fill(nights.locked(night_id), text(body, "csv", 20_000),
                        nights.place(text(body, "hub")) if body.get("hub") else sample.HUB)
        nights.work_out(night_id)
    elif what == "scans":
        more["results"] = nights.scans(night_id, text(body, "van"), _scans(body))
    else:
        raise Refused(404, "There is nothing here.")
    return shown(night_id, **more)


def _scans(body: dict) -> list[dict]:
    items = body.get("scans")
    if not isinstance(items, list) or not 1 <= len(items) <= 60 or not all(isinstance(i, dict) for i in items):
        raise Refused(422, "Send between 1 and 60 scans.")
    out = []
    for i in items:
        try:
            orders = i.get("orders")
            if orders is not None and not (isinstance(orders, list) and all(isinstance(o, str) for o in orders)):
                raise Refused(422, "The orders of a scan must be a list.")
            order = text(i, "order") if i.get("order") else ""
            out.append({"orders": orders, "order": order, "id": uuid.UUID(str(i.get("id"))), "position": whole(i, "position", 100),
                        "at": whole(i, "at", 1439)})
        except ValueError:
            raise Refused(422, "A scan has no valid id.") from None
    return out
