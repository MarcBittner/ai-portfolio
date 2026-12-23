from __future__ import annotations

import csv
import json
import mimetypes
from datetime import date
from functools import wraps

from django.conf import settings
from django.core.management import call_command
from django.db import transaction
from django.http import FileResponse, HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import rules, service
from .models import Application, AuditEvent, Loan, Program, ProgramVersion


def action(view):
    """POST with a JSON object; a rule refusal is a 409 with a sentence for the operator."""

    @require_POST
    @wraps(view)
    def wrapped(request: HttpRequest, *args, **kwargs):
        try:
            body = json.loads(request.body or b"{}")
            if not isinstance(body, dict):
                raise ValueError
            with transaction.atomic():
                return JsonResponse(view(body, *args, **kwargs))
        except service.Refused as e:
            return JsonResponse({"error": str(e)}, status=409)
        except (Application.DoesNotExist, Loan.DoesNotExist, Program.DoesNotExist):
            return JsonResponse({"error": "Not found"}, status=404)
        except (ValueError, KeyError, TypeError):
            return JsonResponse({"error": "Check the values entered."}, status=422)

    return wrapped


def history(ref: str) -> list[dict]:
    return list(AuditEvent.objects.filter(subject=ref).order_by("id").values("action", "detail"))


def application_json(a: Application) -> dict:
    return {"ref": a.ref, "applicant": a.applicant, "program": a.program.name, "school": a.program.school,
            "status": a.status, "facts": a.facts, "decision": a.decision,
            "self_certified": bool(a.self_certified_on),
            "earliest_disbursement": service.earliest_disbursement(a).isoformat() if a.final_disclosed_on else None,
            "history": history(a.ref)}


def loan_json(loan: Loan) -> dict:
    return {"ref": loan.ref, "borrower": loan.borrower, "school": loan.program.school, "program": loan.program.name,
            "original": loan.principal_cents, "rate": loan.rate_bps / 100, "installment": loan.installment_cents,
            "first_due": loan.first_due_on.isoformat(), "attempts": service.attempts(loan),
            "history": history(loan.ref), **service.loan_state(loan)}


def program_json(p: Program) -> dict:
    v = service.current(p)
    return {"code": p.code, "name": p.name, "school": p.school, "version": v.number, "settings": v.settings,
            "versions": list(p.versions.order_by("-number").values("number", "note"))}


def report_rows() -> list[dict]:
    rows = []
    for p in Program.objects.order_by("id"):
        loans = [(loan, service.loan_state(loan)) for loan in Loan.objects.filter(program=p)]
        disbursed = sum(loan.principal_cents for loan, _ in loans)
        repaid = sum(s["principal_repaid"] for _, s in loans)
        outstanding = sum(s["principal"] for _, s in loans)
        capitalized = sum(s["capitalized"] for _, s in loans)
        late = sum(s["principal"] for _, s in loans if s["days_past_due"] >= 30)
        rows.append({"school": p.school, "program": p.name, "loans": len(loans), "disbursed": disbursed,
                     "capitalized": capitalized, "repaid": repaid, "outstanding": outstanding, "late_30": late,
                     "late_30_pct": round(100 * late / outstanding, 1) if outstanding else 0,
                     "difference": disbursed + capitalized - repaid - outstanding})
    return rows


@require_GET
def state(request: HttpRequest) -> JsonResponse:
    apps = Application.objects.select_related("program").order_by("ref")
    loans = Loan.objects.select_related("program").order_by("ref")
    reasons: dict[str, int] = {}
    for a in apps:
        for r in (a.decision or {}).get("reasons", []):
            reasons[r] = reasons.get(r, 0) + 1
    return JsonResponse({
        "book_date": service.BOOK_DATE.isoformat(),
        "applications": [application_json(a) for a in apps],
        "loans": [loan_json(loan) for loan in loans],
        "programs": [program_json(p) for p in Program.objects.order_by("id")],
        "report": report_rows(), "decline_reasons": reasons})


@action
def decide(body: dict, ref: str) -> dict:
    app = service.application(ref)
    service.run_decision(app)
    return application_json(app)


@action
def review(body: dict, ref: str) -> dict:
    app = service.application(ref)
    service.manual_review(app, bool(body["approve"]), str(body["note"]))
    return application_json(app)


@action
def step(body: dict, ref: str, name: str) -> dict:
    app = service.application(ref)
    if name == "accept":
        service.accept(app)
    elif name == "self-certify":
        service.self_certify(app)
    elif name == "final-disclosure":
        service.final_disclosure(app)
    else:
        service.disburse(app, date.fromisoformat(body["on"]))
    return application_json(app)


@action
def payment(body: dict, ref: str) -> dict:
    loan = Loan.objects.select_related("program").get(ref=ref)
    message = service.post_payment(loan, int(body["cents"]), str(body["reference"]))
    return {"message": message}


@action
def forbearance(body: dict, ref: str) -> dict:
    service.forbear(Loan.objects.get(ref=ref))
    return {"message": "Forbearance granted."}


@action
def call(body: dict, ref: str) -> dict:
    service.contact(Loan.objects.get(ref=ref))
    return {"message": "Call attempt logged."}


LIMITS = {"min_score": (300, 850), "max_dti": (1, 100), "annual_limit": (100_000, 10_000_000),
          "rate_bps": (0, 3000), "fee_bps": (0, 1000), "term_months": (12, 240), "deferral_months": (0, 60)}


def draft_settings(current: dict, body: dict) -> dict:
    out = dict(current)
    for key, (low, high) in LIMITS.items():
        if key in body:
            value = int(body[key])
            if not low <= value <= high:
                raise service.Refused(f"{key.replace('_', ' ')} must be between {low} and {high}.")
            out[key] = value
    if "states" in body:
        states = sorted({str(s).strip().upper() for s in body["states"] if str(s).strip()})
        if not states or any(len(s) != 2 or not s.isalpha() for s in states):
            raise service.Refused("Licensed states are two-letter codes, at least one.")
        out["states"] = states
    return out


def impact(program: Program, proposed: dict) -> list[dict]:
    now = service.current(program).settings
    changes = []
    for a in Application.objects.filter(program=program, status="new").order_by("ref"):
        before, after = rules.decide(a.facts, now), rules.decide(a.facts, proposed)
        if (before["outcome"], before["amount"]) != (after["outcome"], after["amount"]):
            changes.append({"ref": a.ref, "applicant": a.applicant,
                            "before": before["outcome"], "before_amount": before["amount"],
                            "after": after["outcome"], "after_amount": after["amount"]})
    return changes


@action
def preview(body: dict, code: str) -> dict:
    p = Program.objects.get(code=code)
    return {"changes": impact(p, draft_settings(service.current(p).settings, body))}


@action
def publish(body: dict, code: str) -> dict:
    p = Program.objects.select_for_update().get(code=code)
    now = service.current(p)
    proposed = draft_settings(now.settings, body)
    note = str(body.get("note", "")).strip()
    if proposed == now.settings:
        raise service.Refused("Nothing changed.")
    if len(note) < 10:
        raise service.Refused("Write a change note of at least 10 characters.")
    ProgramVersion.objects.create(program=p, number=now.number + 1, settings=proposed, note=note[:200])
    service.audit(p.code, "published", f"version {now.number + 1}: {note}")
    return program_json(p)


@require_POST
def reset(request: HttpRequest) -> JsonResponse:
    call_command("seed")
    return JsonResponse({"ok": True})


@require_GET
def report_csv(request: HttpRequest) -> HttpResponse:
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="portfolio-report.csv"'
    writer = csv.writer(response)
    writer.writerow(["school", "program", "loans", "disbursed", "capitalized_interest", "principal_repaid",
                     "outstanding", "late_30_plus", "late_30_pct", "tie_out_difference"])
    for r in report_rows():
        money = [f"{r[k] / 100:.2f}" for k in ("disbursed", "capitalized", "repaid", "outstanding", "late_30")]
        writer.writerow([r["school"], r["program"], r["loans"], *money, r["late_30_pct"],
                         f"{r['difference'] / 100:.2f}"])
    return response


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok", "programs": Program.objects.count()})


@require_GET
def frontend(request: HttpRequest, path: str = "") -> HttpResponse:
    root = settings.WEB_DIST.resolve()
    target = (root / path).resolve()
    if not target.is_file() or root not in target.parents:
        target = root / "index.html"
    if not target.is_file():
        return HttpResponse("The web app is not built.", status=404)
    return FileResponse(target.open("rb"), content_type=mimetypes.guess_type(target.name)[0])
