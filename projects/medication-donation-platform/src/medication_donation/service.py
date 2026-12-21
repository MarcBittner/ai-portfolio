import hashlib
import json
from datetime import date, timedelta

from django.core.management import call_command
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import audit, rules, state_rules
from .models import (
    AuditEvent,
    Donation,
    DonationLine,
    PartnerMessage,
    ScreeningRun,
    Sku,
    StateRule,
)

RULE_VERSION = state_rules.RULE_VERSION
_BOOTSTRAPPED = False

BUCKETS = [
    ("expired", "Expired", None, -1),
    ("0_30", "0-30 days", 0, 30),
    ("31_90", "31-90 days", 31, 90),
    ("91_180", "91-180 days", 91, 180),
    ("181_plus", "181+ days", 181, None),
]


class ServiceError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: list[str] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or []


def today() -> date:
    return date.today()


def bootstrap() -> None:
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED:
        return
    call_command("migrate", run_syncdb=True, verbosity=0, interactive=False)
    from . import seed

    if not StateRule.objects.exists():
        seed.seed_all()
    _BOOTSTRAPPED = True


def reset() -> None:
    for model in (ScreeningRun, DonationLine, Donation, PartnerMessage, AuditEvent, Sku, StateRule):
        model.objects.all().delete()
    from . import seed

    seed.seed_all()


def bucket_key(days: int) -> str:
    if days < 0:
        return "expired"
    for key, _label, low, high in BUCKETS:
        if key == "expired":
            continue
        if low is not None and days < low:
            continue
        if high is None or days <= high:
            return key
    return "181_plus"


def state_rule_for(state: str) -> dict:
    row = StateRule.objects.filter(pk=state).first()
    if row is None:
        raise ServiceError(404, "unknown_state", f"No rule row for state {state or '(blank)'}.")
    return {
        "state": row.state,
        "name": row.name,
        "min_shelf_life_days": row.min_shelf_life_days,
        "accepts_interstate": row.accepts_interstate,
        "controlled_allowed": row.controlled_allowed,
        "cold_chain_carrier_required": row.cold_chain_carrier_required,
        "donor_registration_required": row.donor_registration_required,
        "profile": row.profile,
    }


def line_fingerprint(donation: Donation, line: DonationLine) -> str:
    payload = {
        "reference": donation.reference,
        "donor_state": donation.donor_state,
        "destination_state": donation.destination_state,
        "donor_registered": donation.donor_registered,
        "line_no": line.line_no,
        "sku_id": line.sku_id,
        "lot": line.lot,
        "expires_on": line.expires_on.isoformat(),
        "quantity": line.quantity,
        "storage": line.storage,
        "cold_chain_validated": line.cold_chain_validated,
        "controlled": line.sku.controlled,
        "cold_chain": line.sku.cold_chain,
        "recalled": line.sku.recalled,
        "rule_version": RULE_VERSION,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def donation_fingerprint(donation: Donation) -> str:
    parts = []
    for line in donation.lines.select_related("sku").order_by("line_no"):
        parts.append(line_fingerprint(donation, line))
    payload = {"reference": donation.reference, "lines": parts, "rule_version": RULE_VERSION}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _line_facts(donation: Donation, line: DonationLine, days: int) -> dict:
    return {
        "days_to_expiry": days,
        "controlled": line.sku.controlled,
        "cold_chain": line.sku.cold_chain,
        "storage": line.storage,
        "cold_chain_validated": line.cold_chain_validated,
        "recalled": line.sku.recalled,
        "interstate": donation.donor_state != donation.destination_state,
        "donor_registered": donation.donor_registered,
        "quantity": line.quantity,
    }


@transaction.atomic
def screen_donation(donation: Donation) -> tuple[ScreeningRun, bool]:
    """Screen every line against the destination state's rule row; unchanged input records nothing new."""
    rule = state_rule_for(donation.destination_state)
    lines = list(donation.lines.select_related("sku").order_by("line_no"))
    fingerprint = donation_fingerprint(donation)
    latest = donation.screening_runs.order_by("-id").first()
    if latest and latest.source_checksum == fingerprint:
        return latest, False

    previous = {}
    if latest:
        previous = {r["line_id"]: r.get("fingerprint") for r in latest.results}
    now = today()
    results = []
    counts = {"pass": 0, "quarantine": 0, "reject": 0}
    failed_rules: dict[str, int] = {}
    for line in lines:
        days = (line.expires_on - now).days
        outcome, checks = rules.evaluate(rule, _line_facts(donation, line, days))
        counts[outcome] += 1
        for check in checks:
            if not check["passed"]:
                failed_rules[check["code"]] = failed_rules.get(check["code"], 0) + 1
        fp = line_fingerprint(donation, line)
        results.append(
            {
                "line_id": line.id,
                "line_no": line.line_no,
                "sku_id": line.sku_id,
                "sku_name": line.sku.name,
                "lot": line.lot,
                "expires_on": line.expires_on.isoformat(),
                "quantity": line.quantity,
                "storage": line.storage,
                "cold_chain_validated": line.cold_chain_validated,
                "days_to_expiry": days,
                "outcome": outcome,
                "checks": checks,
                "fingerprint": fp,
            }
        )
        if previous.get(line.id) != fp:
            line.screen_outcome = outcome
            if outcome == rules.REJECT:
                line.recert_status = DonationLine.Recert.REJECTED
            else:
                line.recert_status = DonationLine.Recert.PENDING
            line.recertified_by = ""
            line.recertified_at = None
            line.recert_note = ""
            line.save()
    summary = {
        "lines": len(lines),
        **counts,
        "failed_rules": dict(sorted(failed_rules.items())),
    }
    all_rejected = bool(lines) and counts["reject"] == len(lines)
    donation.status = Donation.Status.REJECTED if all_rejected else Donation.Status.SCREENED
    donation.screened_at = timezone.now()
    donation.rule_version = RULE_VERSION
    donation.source_checksum = fingerprint
    donation.save()
    run = ScreeningRun.objects.create(
        donation=donation,
        source_checksum=fingerprint,
        rule_version=RULE_VERSION,
        summary=summary,
        results=results,
    )
    audit.record(
        "donation.screened",
        {
            "reference": donation.reference,
            "summary": {"pass": counts["pass"], "quarantine": counts["quarantine"], "reject": counts["reject"]},
        },
    )
    return run, True


def screen_intake() -> dict:
    created = 0
    screened = 0
    for donation in Donation.objects.filter(status=Donation.Status.INTAKE).order_by("id"):
        _, was_created = screen_donation(donation)
        screened += 1
        created += int(was_created)
    return {"screened": screened, "created": created}


def recertify(
    donation_id: int, line_id: int, pharmacist: str, role: str, decision: str, note: str = ""
) -> DonationLine:
    line = DonationLine.objects.select_related("donation", "sku").filter(donation_id=donation_id, id=line_id).first()
    if line is None:
        raise ServiceError(404, "not_found", f"No line {line_id} on donation {donation_id}.")
    donation = line.donation
    if not donation.screening_runs.exists():
        raise ServiceError(409, "not_screened", "Run compliance screening before recertifying a line.")
    if (role or "").strip().lower() != "pharmacist":
        audit.record(
            "recertification.refused",
            {"reference": donation.reference, "line_no": line.line_no, "role": role or "", "reason": "role_required"},
        )
        raise ServiceError(403, "role_required", "Only a pharmacist can recertify a donation line.")
    if decision not in ("approved", "rejected"):
        raise ServiceError(400, "bad_decision", "Decision must be approved or rejected.")
    if line.screen_outcome == rules.REJECT:
        raise ServiceError(409, "rule_rejected", "Rule-rejected lines cannot be recertified.")
    name = (pharmacist or "").strip()
    if not name:
        raise ServiceError(400, "pharmacist_required", "Enter the recertifying pharmacist's name.")
    line.recert_status = decision
    line.recertified_by = name[:80]
    line.recertified_at = timezone.now()
    line.recert_note = (note or "")[:200]
    line.save()
    audit.record(
        "line.recertified",
        {
            "reference": donation.reference,
            "line_no": line.line_no,
            "sku_id": line.sku_id,
            "decision": decision,
            "pharmacist": name,
        },
    )
    return line


def _active_lines():
    return DonationLine.objects.exclude(recert_status=DonationLine.Recert.REJECTED).exclude(screen_outcome=rules.REJECT)


def expiry_report() -> dict:
    now = today()
    buckets = {key: {"key": key, "label": label, "lines": 0, "units": 0} for key, label, _low, _high in BUCKETS}
    lines_total = 0
    units_total = 0
    for line in _active_lines():
        days = (line.expires_on - now).days
        bucket = buckets[bucket_key(days)]
        bucket["lines"] += 1
        bucket["units"] += line.quantity
        lines_total += 1
        units_total += line.quantity
    return {
        "today": now.isoformat(),
        "skus_total": Sku.objects.count(),
        "lines_total": lines_total,
        "units_total": units_total,
        "buckets": [buckets[key] for key, _label, _low, _high in BUCKETS],
    }


def sku_report(search: str = "", bucket: str = "", limit: int = 25, offset: int = 0) -> dict:
    now = today()
    limit = max(1, min(int(limit), 100))
    offset = max(0, int(offset))
    active = list(
        _active_lines().values("sku_id", "expires_on", "quantity", "recert_status")
    )
    by_sku: dict[str, dict] = {}
    for line in active:
        entry = by_sku.setdefault(line["sku_id"], {"on_hand": 0, "nearest": None})
        if line["recert_status"] == DonationLine.Recert.APPROVED:
            entry["on_hand"] += line["quantity"]
        if entry["nearest"] is None or line["expires_on"] < entry["nearest"]:
            entry["nearest"] = line["expires_on"]
    qs = Sku.objects.all()
    if search:
        qs = qs.filter(Q(sku_id__icontains=search) | Q(name__icontains=search))
    rows = []
    stocked = 0
    for sku in qs:
        entry = by_sku.get(sku.sku_id)
        nearest = entry["nearest"] if entry else None
        if entry is not None:
            stocked += 1
        days = (nearest - now).days if nearest is not None else None
        key = bucket_key(days) if days is not None else "no_stock"
        rows.append(
            {
                "sku_id": sku.sku_id,
                "ndc": sku.ndc,
                "name": sku.name,
                "form": sku.form,
                "strength": sku.strength,
                "controlled": sku.controlled,
                "cold_chain": sku.cold_chain,
                "recalled": sku.recalled,
                "on_hand": entry["on_hand"] if entry else 0,
                "nearest_expiry": nearest.isoformat() if nearest else None,
                "days_to_expiry": days,
                "bucket": key,
            }
        )
    total_all = Sku.objects.count()
    if bucket:
        rows = [row for row in rows if row["bucket"] == bucket]
    rows.sort(key=lambda r: (r["nearest_expiry"] is None, r["nearest_expiry"] or "", r["sku_id"]))
    return {
        "today": now.isoformat(),
        "all": total_all,
        "stocked": stocked,
        "total": len(rows),
        "limit": limit,
        "offset": offset,
        "items": rows[offset : offset + limit],
    }


def overview() -> dict:
    donations = Donation.objects.count()
    intake = Donation.objects.filter(status=Donation.Status.INTAKE).count()
    pending_recert = DonationLine.objects.filter(
        recert_status=DonationLine.Recert.PENDING,
        screen_outcome__in=[rules.PASS, rules.QUARANTINE],
    ).count()
    approved = DonationLine.objects.filter(recert_status=DonationLine.Recert.APPROVED)
    units_available = sum(line.quantity for line in approved)
    if intake:
        next_step = "Screen the intake queue against the 50-state rules"
    elif pending_recert:
        next_step = "Recertify screened lines as a pharmacist"
    elif not PartnerMessage.objects.exists():
        next_step = "Run the partner integration sync and check PHI handling"
    elif not AuditEvent.objects.exists():
        next_step = "Verify the audit hash chain"
    else:
        next_step = "All guided steps recorded; explore the rule evaluator and SKU explorer"
    return {
        "donations": donations,
        "intake": intake,
        "screened": Donation.objects.filter(status=Donation.Status.SCREENED).count(),
        "rejected_donations": Donation.objects.filter(status=Donation.Status.REJECTED).count(),
        "lines_pending_recertification": pending_recert,
        "lines_available": approved.count(),
        "units_available": units_available,
        "skus_tracked": Sku.objects.count(),
        "state_rules": StateRule.objects.count(),
        "partner_messages": PartnerMessage.objects.count(),
        "audit_events": AuditEvent.objects.count(),
        "audit_chain_ok": audit.verify()["ok"],
        "today": today().isoformat(),
        "next_step": next_step,
    }


def _first_sku(**filters) -> Sku:
    sku = Sku.objects.filter(**filters).order_by("sku_id").first()
    if sku is None:
        raise ServiceError(500, "catalog_empty", "The SKU catalogue has not been seeded.")
    return sku


def sample_donation_payload() -> dict:
    now = today()
    normal = _first_sku(controlled=False, cold_chain=False, recalled=False)
    cold = _first_sku(controlled=False, cold_chain=True, recalled=False)
    controlled = _first_sku(controlled=True)
    return {
        "donor_name": "Midwest Health Partners",
        "donor_state": "OH",
        "destination_state": "OH",
        "donor_registered": True,
        "lines": [
            {
                "sku_id": normal.sku_id,
                "lot": "L-3001-A",
                "expires_on": (now + timedelta(days=365)).isoformat(),
                "quantity": 100,
                "storage": "ambient",
                "cold_chain_validated": True,
            },
            {
                "sku_id": cold.sku_id,
                "lot": "L-3001-B",
                "expires_on": (now + timedelta(days=300)).isoformat(),
                "quantity": 40,
                "storage": "refrigerated",
                "cold_chain_validated": True,
            },
            {
                "sku_id": controlled.sku_id,
                "lot": "L-3001-C",
                "expires_on": (now + timedelta(days=240)).isoformat(),
                "quantity": 30,
                "storage": "ambient",
                "cold_chain_validated": True,
            },
        ],
    }


def _next_reference() -> str:
    top = 0
    for ref in Donation.objects.values_list("reference", flat=True):
        if ref.startswith("DON-") and ref[4:].isdigit():
            top = max(top, int(ref[4:]))
    return f"DON-{top + 1}"


@transaction.atomic
def create_donation(payload: dict) -> Donation:
    errors: list[str] = []
    donor_name = str(payload.get("donor_name") or "").strip()
    if not donor_name or len(donor_name) > 120:
        errors.append("donor_name")
    donor_state = str(payload.get("donor_state") or "").upper()
    destination_state = str(payload.get("destination_state") or "").upper()
    for field, value in (("donor_state", donor_state), ("destination_state", destination_state)):
        if not StateRule.objects.filter(pk=value).exists():
            errors.append(field)
    donor_registered = payload.get("donor_registered", True)
    if not isinstance(donor_registered, bool):
        errors.append("donor_registered")
    raw_lines = payload.get("lines")
    if not isinstance(raw_lines, list) or not raw_lines or len(raw_lines) > 50:
        errors.append("lines")
        raw_lines = []
    parsed_lines = []
    for index, raw in enumerate(raw_lines):
        if not isinstance(raw, dict):
            errors.append(f"lines[{index}]")
            continue
        sku_id = str(raw.get("sku_id") or "")
        sku = Sku.objects.filter(pk=sku_id).first()
        if sku is None:
            errors.append(f"lines[{index}].sku_id")
        lot = str(raw.get("lot") or "").strip()
        if not lot or len(lot) > 24:
            errors.append(f"lines[{index}].lot")
        try:
            expires_on = date.fromisoformat(str(raw.get("expires_on") or ""))
        except ValueError:
            expires_on = None
            errors.append(f"lines[{index}].expires_on")
        quantity = raw.get("quantity")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or not (1 <= quantity <= 10000):
            errors.append(f"lines[{index}].quantity")
        storage = str(raw.get("storage") or "ambient")
        if storage not in ("ambient", "refrigerated", "frozen"):
            errors.append(f"lines[{index}].storage")
        cold_validated = raw.get("cold_chain_validated", True)
        if not isinstance(cold_validated, bool):
            errors.append(f"lines[{index}].cold_chain_validated")
        if sku is not None and expires_on is not None and isinstance(quantity, int):
            parsed_lines.append(
                {
                    "sku": sku,
                    "lot": lot,
                    "expires_on": expires_on,
                    "quantity": quantity,
                    "storage": storage,
                    "cold_chain_validated": bool(cold_validated),
                }
            )
    if errors:
        raise ServiceError(400, "validation_error", "Invalid donation payload: " + ", ".join(errors), fields=errors)
    donation = Donation.objects.create(
        reference=_next_reference(),
        donor_name=donor_name,
        donor_state=donor_state,
        destination_state=destination_state,
        donor_registered=donor_registered,
        status=Donation.Status.INTAKE,
    )
    for line_no, data in enumerate(parsed_lines, start=1):
        DonationLine.objects.create(donation=donation, line_no=line_no, **data)
    audit.record(
        "donation.created",
        {
            "reference": donation.reference,
            "donor_state": donor_state,
            "destination_state": destination_state,
            "lines": len(parsed_lines),
            "channel": "portal",
        },
    )
    return donation


def rule_evaluate(payload: dict) -> dict:
    state = str(payload.get("state") or "").upper()
    rule = state_rule_for(state)
    facts = {
        "days_to_expiry": _int_field(payload, "days_to_expiry", 90),
        "controlled": bool(payload.get("controlled", False)),
        "cold_chain": bool(payload.get("cold_chain", False)),
        "storage": str(payload.get("storage") or ("refrigerated" if payload.get("cold_chain") else "ambient")),
        "cold_chain_validated": bool(payload.get("cold_chain_validated", True)),
        "recalled": bool(payload.get("recalled", False)),
        "interstate": bool(payload.get("interstate", False)),
        "donor_registered": bool(payload.get("donor_registered", True)),
        "quantity": _int_field(payload, "quantity", 10),
    }
    outcome, checks = rules.evaluate(rule, facts)
    return {"state": rule, "facts": facts, "decision": outcome, "checks": checks}


def _int_field(payload: dict, name: str, default: int) -> int:
    value = payload.get(name, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ServiceError(400, "bad_number", f"{name} must be an integer.") from None
