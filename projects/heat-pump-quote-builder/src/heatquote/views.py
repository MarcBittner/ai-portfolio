from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import evaluate, extract, facts, llm, pricing, schedule
from .models import Booking, Quote
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
MAX_NOTES = 2000
MAX_QUOTES = 2000


def _visitor(request) -> str:
    return re.sub(r"[^A-Za-z0-9-]", "", request.headers.get("x-visitor-id", ""))[:64] or "anonymous"


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _error(message: str, status: int = 400, **extra) -> JsonResponse:
    return JsonResponse({"error": message, **extra}, status=status)


def _today() -> date:
    return timezone.localdate()


def _taken(visitor: str) -> set:
    return set(Booking.objects.filter(visitor=visitor).values_list("crew", "day"))


@require_GET
def index(request):
    return HttpResponse((STATIC / "index.html").read_text(), content_type="text/html; charset=utf-8")


@require_GET
def app_js(request):
    path = STATIC / "app.js"
    if not path.exists():
        return _error("UI not built: run the Docker build", 404)
    return HttpResponse(path.read_bytes(), content_type="text/javascript; charset=utf-8")


@require_GET
def health(request):
    return JsonResponse({"ok": True, "model_configured": llm.enabled()})


@require_GET
def config(request):
    fields = [{"key": k, "label": f["label"], "options": f.get("options")} for k, f in facts.FIELDS.items()]
    return JsonResponse({"samples": SAMPLES, "fields": fields})


@require_POST
def read_notes(request):
    body = _body(request)
    notes = str(body.get("notes", "")).strip()
    if not notes:
        return _error("paste some site-visit notes first")
    if len(notes) > MAX_NOTES:
        return _error(f"notes are limited to {MAX_NOTES} characters")
    return JsonResponse(extract.read(notes, visitor=_visitor(request), use_model=body.get("model") is not False))


@require_POST
def make_quote(request):
    try:
        q = pricing.quote(_body(request).get("facts") or {})
    except pricing.MissingFacts as e:
        return _error(str(e), 422, missing=e.fields)
    except (ValueError, TypeError, AttributeError) as e:
        return _error(str(e), 422)
    return JsonResponse({**q, "slot": schedule.propose(q, _today(), _taken(_visitor(request)))})


@require_POST
def book(request):
    body, visitor = _body(request), _visitor(request)
    try:
        # Prices are recomputed here: a total sent by the browser is never trusted.
        q = pricing.quote(body.get("facts") or {})
    except (ValueError, TypeError, AttributeError) as e:
        return _error(str(e), 422)
    slot = schedule.propose(q, _today(), _taken(visitor))
    if not slot["crew"]:
        return _error("no crew has an opening", 409)
    if body.get("crew") != slot["crew"] or body.get("days") != slot["days"]:
        return _error("that slot is no longer free; here is the next one", 409, slot=slot)
    if Quote.objects.count() >= MAX_QUOTES:
        Quote.objects.order_by("created").first().delete()
    try:
        with transaction.atomic():
            saved = Quote.objects.create(visitor=visitor, customer=str(body.get("customer") or "New customer")[:80], facts=q["facts"], lines=q["lines"], total=q["total"])
            for day in slot["days"]:
                Booking.objects.create(quote=saved, visitor=visitor, crew=slot["crew"], day=date.fromisoformat(day))
    except IntegrityError:
        return _error("that crew was just booked for one of those days", 409)
    return JsonResponse({"id": saved.id, "crew": slot["crew"], "days": slot["days"]}, status=201)


@require_GET
def board(request):
    today = _today()
    jobs = []
    for quote in Quote.objects.filter(visitor=_visitor(request)).prefetch_related("days").order_by("created"):
        days = sorted(b.day for b in quote.days.all())
        if not days:
            continue
        q = pricing.quote(quote.facts)
        jobs.append({"id": quote.id, "customer": quote.customer, "total": quote.total, "crew": quote.days.all()[0].crew, "days": [d.isoformat() for d in days], "steps": schedule.fulfillment(q, today, days)})
    return JsonResponse({"jobs": sorted(jobs, key=lambda j: j["days"][0])})


@require_GET
def eval_report(request):
    return JsonResponse(evaluate.run())
