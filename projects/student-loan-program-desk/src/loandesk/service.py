from __future__ import annotations

from datetime import date

from django.db import IntegrityError, transaction

from . import rules
from .models import Application, AuditEvent, LedgerEntry, Loan, Program, ProgramVersion

BOOK_DATE = date(2026, 12, 1)
CONTACT_LIMIT = 7


class Refused(Exception):
    """A rule blocked the action; the message is shown to the operator."""


def audit(subject: str, action: str, detail: str) -> None:
    AuditEvent.objects.create(subject=subject, action=action, detail=detail[:300])


def current(program: Program) -> ProgramVersion:
    return program.versions.order_by("-number").first()


def application(ref: str) -> Application:
    return Application.objects.select_related("program").select_for_update().get(ref=ref)


def run_decision(app: Application) -> None:
    if app.status not in ("new", "review"):
        raise Refused("This application already has a decision. Decisions are not overwritten.")
    version = current(app.program)
    result = rules.decide(app.facts, version.settings)
    result["program_version"] = version.number
    if result["outcome"] == "approved":
        result["disclosure"] = rules.disclosure(result["amount"], version.settings)
    app.status, app.decision = result["outcome"], result
    app.save()
    audit(app.ref, "decision", f"{result['outcome']} under program version {version.number}")


def manual_review(app: Application, approve: bool, note: str) -> None:
    if app.status != "review":
        raise Refused("Only applications waiting for review can be reviewed.")
    if len(note.strip()) < 10:
        raise Refused("Write a note of at least 10 characters saying what you checked.")
    result = dict(app.decision)
    settings = app.program.versions.get(number=result["program_version"]).settings
    if approve:
        result["outcome"] = "approved"
        result["disclosure"] = rules.disclosure(result["amount"], settings)
    else:
        flagged = {"Credit score": "Credit score near the program minimum",
                   "Enrollment": "Enrollment could not be verified"}
        result.update(outcome="declined", amount=0,
                      reasons=[flagged.get(c["rule"], c["rule"]) for c in result["checks"] if c["result"] == "review"])
    result["review_note"] = note.strip()
    app.status, app.decision = result["outcome"], result
    app.save()
    audit(app.ref, "manual review", f"{result['outcome']}: {note.strip()}")


def accept(app: Application) -> None:
    if app.status != "approved":
        raise Refused("Only an approved offer can be accepted.")
    app.status, app.accepted_on = "accepted", BOOK_DATE
    app.save()
    audit(app.ref, "accepted", "Borrower accepted within the 30 day window")


def self_certify(app: Application) -> None:
    if app.status != "accepted":
        raise Refused("The borrower accepts the offer before self-certifying.")
    app.self_certified_on = BOOK_DATE
    app.save()
    audit(app.ref, "self-certification", "Self-certification form on file")


def final_disclosure(app: Application) -> None:
    if app.status != "accepted":
        raise Refused("The borrower accepts the offer before the final disclosure goes out.")
    if not app.self_certified_on:
        raise Refused("Self-certification is missing. It is required before the loan can be made (12 CFR 1026.48(e)).")
    app.status, app.final_disclosed_on = "final_sent", BOOK_DATE
    app.save()
    audit(app.ref, "final disclosure", "Sent; right to cancel period started")


def earliest_disbursement(app: Application) -> date:
    # The right to cancel runs to midnight of the third business day, so funds move on the next one.
    return rules.add_business_days(app.final_disclosed_on, 4)


def disburse(app: Application, on: date) -> Loan:
    if app.status != "final_sent":
        raise Refused("Send the final disclosure first.")
    earliest = earliest_disbursement(app)
    if on < earliest:
        raise Refused(f"The borrower can still cancel. The earliest disbursement date is {earliest.isoformat()} "
                      "(12 CFR 1026.48(d)).")
    d = app.decision["disclosure"]
    version = app.program.versions.get(number=app.decision["program_version"])
    loan = Loan.objects.create(
        ref="LN-" + app.ref.split("-")[1], program=app.program, borrower=app.applicant,
        principal_cents=d["loan_amount"], deferred_interest_cents=d["deferred_interest"],
        rate_bps=version.settings["rate_bps"],
        installment_cents=d["monthly_payment"], disbursed_on=on,
        first_due_on=rules.add_months(on, d["deferral_months"] + 1))
    app.status = "disbursed"
    app.save()
    audit(app.ref, "disbursed", f"{rules.money(d['loan_amount'])} on {on.isoformat()} as {loan.ref}")
    return loan


def loan_state(loan: Loan) -> dict:
    entries = list(loan.entries.values("kind", "on", "amount_cents", "reference"))
    return rules.replay(loan.principal_cents, loan.rate_bps, loan.installment_cents, loan.first_due_on, entries,
                        BOOK_DATE, loan.deferred_interest_cents)


def post_payment(loan: Loan, cents: int, reference: str) -> str:
    reference = reference.strip().upper()
    if not reference or len(reference) > 40:
        raise Refused("Enter the processor's payment reference.")
    seen = LedgerEntry.objects.filter(reference=reference).first()
    if seen:
        return (f"{reference} was already posted on {seen.on.isoformat()} for {rules.money(seen.amount_cents)}. "
                "Nothing changed.")
    state = loan_state(loan)
    if cents <= 0 or cents > state["principal"] + state["interest"]:
        raise Refused("The amount must be above zero and no more than the payoff balance.")
    try:
        with transaction.atomic():
            LedgerEntry.objects.create(loan=loan, kind="payment", on=BOOK_DATE, amount_cents=cents,
                                       reference=reference)
    except IntegrityError:
        return f"{reference} was already posted. Nothing changed."
    audit(loan.ref, "payment", f"{rules.money(cents)} ref {reference}")
    return f"Posted {rules.money(cents)}."


def forbear(loan: Loan) -> None:
    if loan.entries.filter(kind="forbearance").exists():
        raise Refused("This loan has already had its hardship forbearance.")
    if not loan_state(loan)["past_due"]:
        raise Refused("The loan is current; there is nothing to defer.")
    LedgerEntry.objects.create(loan=loan, kind="forbearance", on=BOOK_DATE)
    audit(loan.ref, "forbearance", "Past due installments deferred, next 3 skipped, interest still accrues")


def attempts(loan: Loan) -> int:
    return AuditEvent.objects.filter(subject=loan.ref, action="contact attempt").count()


def contact(loan: Loan) -> None:
    if not loan_state(loan)["past_due"]:
        raise Refused("The loan is not past due.")
    if attempts(loan) >= CONTACT_LIMIT:
        raise Refused(f"Program policy allows {CONTACT_LIMIT} call attempts in 7 days. This borrower has had them all.")
    audit(loan.ref, "contact attempt", "Outbound call logged")
