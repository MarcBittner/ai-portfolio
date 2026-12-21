import hashlib
import json
from datetime import date, datetime, timedelta

from django.core.management import call_command
from django.db import transaction

from . import legacy
from .models import Application, Decision, LegacyRecord, Quarantine, SyncRun

RULE_VERSION = "2026.12"
STATUS = {"P": "pending", "A": "approved", "D": "denied", "R": "referred"}
OUTCOME_CODE = {"approved": "A", "denied": "D"}
DOB_FORMATS = ("%m/%d/%Y", "%Y-%m-%d", "%Y%m%d")
LEGACY_FIELDS = (
    "shard", "name_raw", "dob_raw", "country", "visa_class", "status_code", "filed_raw",
    "passport_expiry_raw", "stay_days", "prior_denials", "sponsor",
)


def bootstrap() -> None:
    call_command("migrate", run_syncdb=True, verbosity=0, interactive=False)
    if not LegacyRecord.objects.exists():
        legacy.seed()


def reset() -> None:
    for model in (Decision, Application, Quarantine, SyncRun, LegacyRecord):
        model.objects.all().delete()
    legacy.seed()


def checksum(rec: LegacyRecord) -> str:
    payload = json.dumps([getattr(rec, f) for f in LEGACY_FIELDS], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def parse_date(raw: str, formats=DOB_FORMATS) -> date:
    for fmt in formats:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unreadable date {raw!r}")


def parse_name(raw: str) -> tuple[str, str]:
    if "," in raw:
        family, given = (p.strip() for p in raw.split(",", 1))
    else:
        *head, family = raw.split() or [""]
        given = " ".join(head)
    if not given or not family:
        raise ValueError(f"unreadable name {raw!r}")
    return given.title(), family.title()


def to_fields(rec: LegacyRecord) -> dict:
    given, family = parse_name(rec.name_raw)
    return {
        "given_name": given,
        "family_name": family,
        "birth_date": parse_date(rec.dob_raw),
        "country": rec.country,
        "category": rec.visa_class,
        "status": STATUS.get(rec.status_code, "pending"),
        "filed_on": parse_date(rec.filed_raw, ("%Y%m%d",)),
        "passport_expiry": parse_date(rec.passport_expiry_raw, ("%Y-%m-%d",)),
        "stay_days": rec.stay_days,
        "prior_denials": rec.prior_denials,
        "has_sponsor": rec.sponsor == "Y",
        "legacy_status": rec.status_code,
    }


def sync() -> dict:
    """Idempotent upsert keyed on the legacy id; a row whose checksum is unchanged is not touched."""
    counts = {"inserted": 0, "updated": 0, "unchanged": 0, "quarantined": 0}
    existing = {a.legacy_id: a for a in Application.objects.all()}
    with transaction.atomic():
        for rec in LegacyRecord.objects.order_by("legacy_id"):
            digest = checksum(rec)
            current = existing.get(rec.legacy_id)
            if current and current.source_checksum == digest:
                counts["unchanged"] += 1
                continue
            try:
                fields = to_fields(rec)
            except ValueError as exc:
                Quarantine.objects.update_or_create(
                    legacy_id=rec.legacy_id, defaults={"reason": str(exc), "source_checksum": digest}
                )
                counts["quarantined"] += 1
                continue
            Quarantine.objects.filter(legacy_id=rec.legacy_id).delete()
            if current:
                for k, v in fields.items():
                    setattr(current, k, v)
                current.source_checksum = digest
                current.save()
                counts["updated"] += 1
            else:
                Application.objects.create(legacy_id=rec.legacy_id, source_checksum=digest, **fields)
                counts["inserted"] += 1
        SyncRun.objects.create(**counts)
    return counts


def reconcile() -> dict:
    legacy_rows = {r.legacy_id: r for r in LegacyRecord.objects.all()}
    apps = {a.legacy_id: a for a in Application.objects.all()}
    quarantined = {q.legacy_id: q for q in Quarantine.objects.all()}
    not_migrated = sorted(i for i in legacy_rows if i not in apps and i not in quarantined)
    changed = sorted(i for i, a in apps.items() if i in legacy_rows and checksum(legacy_rows[i]) != a.source_checksum)
    orphaned = sorted(i for i in apps if i not in legacy_rows)
    agree, disagree = 0, []
    for a in apps.values():
        d = a.decisions.first()
        if d and a.legacy_status in "AD" and a.legacy_status:
            if OUTCOME_CODE.get(d.outcome) == a.legacy_status:
                agree += 1
            else:
                disagree.append(a.legacy_id)
    return {
        "legacy_total": len(legacy_rows),
        "migrated": len(apps),
        "quarantined": [{"legacy_id": q.legacy_id, "reason": q.reason} for q in quarantined.values()],
        "not_yet_migrated": not_migrated,
        "changed_since_sync": changed,
        "orphaned_in_new": orphaned,
        "in_sync": not (not_migrated or changed),
        "parity": {"compared": agree + len(disagree), "agree": agree, "disagree": sorted(disagree)},
    }


def evaluate(a: Application) -> tuple[str, list[dict]]:
    reasons = []
    if a.passport_expiry < a.filed_on + timedelta(days=183):
        reasons.append({"code": "PASSPORT_VALIDITY", "effect": "deny",
                        "detail": "Passport expires less than six months after filing."})
    if a.category == "F1" and not a.has_sponsor:
        reasons.append({"code": "NO_SPONSOR", "effect": "deny", "detail": "Student category needs a sponsor."})
    if a.category == "B2" and a.stay_days > 180:
        reasons.append({"code": "STAY_EXCEEDS_LIMIT", "effect": "refer",
                        "detail": f"Requested stay of {a.stay_days} days is over the 180 day tourist limit."})
    if a.prior_denials >= 2:
        reasons.append({"code": "PRIOR_DENIALS", "effect": "refer",
                        "detail": f"{a.prior_denials} earlier denials need an officer's review."})
    effects = {r["effect"] for r in reasons}
    outcome = "denied" if "deny" in effects else "referred" if "refer" in effects else "approved"
    return outcome, reasons


def adjudicate(a: Application) -> tuple[Decision, bool]:
    """Same inputs give the same decision: an identical latest decision is returned instead of a new row."""
    outcome, reasons = evaluate(a)
    last = a.decisions.first()
    if last and (last.outcome, last.reasons, last.rule_version, last.source_checksum) == (
        outcome, reasons, RULE_VERSION, a.source_checksum
    ):
        return last, False
    return Decision.objects.create(
        application=a, outcome=outcome, reasons=reasons, rule_version=RULE_VERSION,
        source_checksum=a.source_checksum,
    ), True
