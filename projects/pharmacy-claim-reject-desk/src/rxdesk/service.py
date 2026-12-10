"""Claim workflow. Every read and write is scoped to one pharmacy."""
from __future__ import annotations

from django.db import transaction

from rxdesk import drafts, payer
from rxdesk.data import CLAIMS, PHARMACIES
from rxdesk.models import AuditEvent, Claim, Pharmacy
from rxdesk.resolver import REJECTS, resolve

MIN_REASON = 10


class Refused(Exception):
    def __init__(self, message: str, status: int = 422, problems: list[str] | None = None) -> None:
        super().__init__(message)
        self.message, self.status, self.problems = message, status, problems or []


@transaction.atomic
def seed(slug: str | None = None) -> None:
    for s, name in PHARMACIES:
        if slug and s != slug:
            continue
        pharmacy, _ = Pharmacy.objects.get_or_create(slug=s, defaults={"name": name})
        pharmacy.claims.all().delete()
        for row in CLAIMS[s]:
            Claim.objects.create(pharmacy=pharmacy, **row)


def get(slug: str, ref: str) -> Claim:
    try:
        return Claim.objects.select_related("pharmacy").get(pharmacy__slug=slug, ref=ref)
    except Claim.DoesNotExist:
        raise Refused("no such claim at this pharmacy", 404) from None


def view(claim: Claim) -> dict:
    return {
        "ref": claim.ref, "patient": claim.patient, "drug": claim.drug, "plan": claim.plan,
        "reject_code": claim.reject_code, "reject_text": REJECTS.get(claim.reject_code, "Unknown"),
        "facts": claim.facts, "note": claim.facts.get("note", ""), "status": claim.status, "outcome": claim.outcome,
        "events": [{"actor": e.actor, "action": e.action, "detail": e.detail, "at": e.at.isoformat()}
                   for e in claim.events.all()],
    }


def _for_draft(claim: Claim) -> dict:
    return {"ref": claim.ref, "patient": claim.patient, "drug": claim.drug, "plan": claim.plan,
            "pharmacy": claim.pharmacy.name, "reject_code": claim.reject_code, "facts": claim.facts}


def _fix(claim: Claim):
    return resolve(claim.reject_code, claim.facts)


def work(slug: str, ref: str, visitor: str = "") -> dict:
    claim = get(slug, ref)
    fix = _fix(claim)
    message = drafts.draft(_for_draft(claim), fix, visitor)
    AuditEvent.objects.create(claim=claim, actor="agent", action="proposed",
                              detail=f"{fix.title} (draft: {message['source']})")
    return {"fix": fix.to_dict(), "draft": message, "claim": view(claim)}


def check_draft(slug: str, ref: str, text: str) -> list[str]:
    claim = get(slug, ref)
    return drafts.check(text, _for_draft(claim), _fix(claim))


def approve(slug: str, ref: str, message: str, reason: str = "") -> dict:
    claim = get(slug, ref)
    if claim.status != Claim.OPEN:
        raise Refused("this claim was already actioned", 409)
    fix = _fix(claim)
    if not fix.allowed:
        raise Refused("this claim has no automated fix")
    if fix.needs_reason and len(reason.strip()) < MIN_REASON:
        raise Refused(f"this override needs a written reason ({MIN_REASON}+ characters)")
    problems = drafts.check(message, _for_draft(claim), fix)
    if problems:
        raise Refused("the message did not pass the check", problems=problems)

    facts = {**claim.facts, **fix.changes}
    if fix.action == "schedule_refill":
        status, outcome = Claim.SCHEDULED, f"Will resubmit on {fix.send_on}; patient text queued."
    elif fix.action == "resubmit_now" or (fix.audience in ("payer", "pharmacist") and fix.changes) \
            or fix.action == "reduce_quantity":
        left = payer.adjudicate(claim.reject_code, facts)
        if left:
            status, outcome = Claim.OPEN, f"Insurer still rejects with code {left}."
        else:
            status, outcome = Claim.PAID, "Resubmitted to the simulated insurer: PAID."
    else:
        who = fix.audience if fix.audience != "pharmacist" else "pharmacy staff"
        status, outcome = Claim.WAITING, f"Message queued to the {who}; waiting for a reply."

    with transaction.atomic():
        # Conditional update: of two simultaneous approvals only one can move the claim out of "open".
        moved = Claim.objects.filter(pk=claim.pk, status=Claim.OPEN).update(status=status, outcome=outcome, facts=facts)
        if not moved:
            raise Refused("this claim was already actioned", 409)
        detail = fix.title + (f". Reason: {reason.strip()}" if reason.strip() else "")
        AuditEvent.objects.create(claim=claim, actor="pharmacist", action="approved", detail=detail)
        AuditEvent.objects.create(claim=claim, actor="system", action=status, detail=outcome)
    return view(get(slug, ref))
