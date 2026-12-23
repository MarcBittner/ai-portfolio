import hashlib
import json
import time

from django.db import IntegrityError, transaction

from .credit import decide, stipulations_for
from .models import Application, Event, Funding, Program


class Rejected(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def submit(key: str, deal: dict) -> tuple[Application, bool]:
    """Returns (application, created). The same key always returns the same application."""
    digest = hashlib.sha256(json.dumps(deal, sort_keys=True).encode()).hexdigest()
    started = time.perf_counter()
    offers = decide(Program.objects.order_by("id"), deal)
    status = Application.PREQUALIFIED if any(o["approved"] for o in offers) else Application.DECLINED
    try:
        with transaction.atomic():
            app = Application.objects.create(
                key=key, payload_hash=digest, status=status, offers=offers, **deal
            )
            app.decision_ms = round((time.perf_counter() - started) * 1000, 1)
            app.save(update_fields=["decision_ms"])
            Event.objects.create(application=app, text=f"Submitted by {app.dealer}: {status}.")
        return app, True
    except IntegrityError:
        app = Application.objects.filter(key=key).first()
        if app is None:
            raise
        if app.payload_hash != digest:
            raise Rejected("This request key was already used for a different application.") from None
        return app, False


def _locked(app_id: int) -> Application:
    app = Application.objects.select_for_update().filter(pk=app_id).first()
    if app is None:
        raise Rejected("No such application.", 404)
    return app


@transaction.atomic
def choose(app_id: int, program_id: int) -> Application:
    app = _locked(app_id)
    offer = next((o for o in app.offers if o["program_id"] == program_id and o["approved"]), None)
    if offer is None:
        raise Rejected("That program did not approve this deal.")
    if app.status == Application.DOCUMENTS and app.chosen == offer:
        return app
    if app.status != Application.PREQUALIFIED:
        raise Rejected("An offer can only be chosen once, before documents are collected.")
    app.chosen, app.status = offer, Application.DOCUMENTS
    app.save(update_fields=["chosen", "status"])
    for name in stipulations_for(app.unit_type):
        app.stipulations.create(name=name)
    Event.objects.create(application=app, text=f"Offer chosen: {offer['program']} at {offer['apr']}%.")
    return app


@transaction.atomic
def receive(app_id: int, stipulation_id: int) -> Application:
    app = _locked(app_id)
    stip = app.stipulations.filter(pk=stipulation_id).first()
    if stip is None:
        raise Rejected("No such document.", 404)
    if not stip.received:
        stip.received = True
        stip.save(update_fields=["received"])
        Event.objects.create(application=app, text=f"Received: {stip.name}.")
    return app


@transaction.atomic
def fund(app_id: int) -> tuple[Application, bool]:
    """Returns (application, funded_now). The row lock makes concurrent calls queue up."""
    app = _locked(app_id)
    if app.status == Application.FUNDED:
        return app, False
    if app.status != Application.DOCUMENTS:
        raise Rejected("Choose an offer before funding.")
    missing = list(app.stipulations.filter(received=False).values_list("name", flat=True))
    if missing:
        raise Rejected(f"Still waiting on: {', '.join(missing)}.")
    Funding.objects.create(application=app, amount_cents=app.chosen["amount_cents"])
    app.status = Application.FUNDED
    app.save(update_fields=["status"])
    Event.objects.create(application=app, text="Funded to the dealer.")
    return app, True
