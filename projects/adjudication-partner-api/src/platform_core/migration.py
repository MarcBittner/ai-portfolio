"""Legacy to Postgres: resumable backfill, change-log catch-up, write-back and the cutover gate."""

import hashlib
from datetime import date, datetime

from django.core.management import call_command
from django.db import connection, transaction

from .models import (
    Application,
    Conflict,
    IdempotencyKey,
    LegacyCase,
    LegacyChange,
    Outbox,
    Quarantine,
    Watermark,
)

NODES = ("east", "central", "west")
PER_NODE = 40
BATCH = 15
FIRST = ["Maria", "Ravi", "Chen", "Amara", "Luis", "Hana", "Ivan", "Sofia", "Kofi", "Mei", "Omar", "Lena"]
LAST = ["Santos", "Patel", "Wang", "Okafor", "Garcia", "Kim", "Petrov", "Rossi", "Mensah", "Tan", "Haddad"]
STATUS = {"P": "pending", "A": "approved", "D": "denied", "R": "referred"}
CODE = {v: k for k, v in STATUS.items()}

VIEWS = """
CREATE OR REPLACE VIEW partner_v1 AS
  SELECT id, reference, family_name || ', ' || given_name AS applicant_name, status FROM platform_core_application;
CREATE OR REPLACE VIEW partner_v2 AS
  SELECT id, reference, given_name, family_name, birth_date, category, status, stay_days, row_version,
         decision_reasons FROM platform_core_application;
CREATE TABLE IF NOT EXISTS queue_history (
  id bigint PRIMARY KEY, office int NOT NULL, status text NOT NULL, filed_at timestamptz NOT NULL);
INSERT INTO queue_history
  SELECT i, i % 40, CASE WHEN i % 97 = 0 THEN 'pending' ELSE 'closed' END,
         timestamptz '2025-01-01' + i * interval '7 min'
  FROM generate_series(1, 60000) i ON CONFLICT DO NOTHING;
CREATE INDEX IF NOT EXISTS queue_history_pending ON queue_history (office, filed_at) WHERE status = 'pending';
ANALYZE queue_history;
"""


def ensure_views() -> None:
    with connection.cursor() as cur:
        cur.execute(VIEWS)


def bootstrap() -> None:
    call_command("migrate", run_syncdb=True, verbosity=0, interactive=False)
    ensure_views()
    if not LegacyCase.objects.exists():
        seed()


def _legacy_row(node: str, n: int) -> LegacyCase:
    i = NODES.index(node) * PER_NODE + n
    first, last = FIRST[i % len(FIRST)], LAST[(i * 5) % len(LAST)]
    y, m, d = 1960 + (i * 7) % 40, 1 + i % 12, 1 + (i * 3) % 28
    dob = [f"{m:02d}/{d:02d}/{y}", f"{y}-{m:02d}-{d:02d}", f"{y}{m:02d}{d:02d}"][NODES.index(node)]
    if (node, n) == ("central", 7):
        dob = "00/00/0000"
    return LegacyCase(
        node=node,
        case_no=n,
        name_raw=f"{last.upper()}, {first.upper()}" if node == "west" else f"{first} {last}",
        dob_raw=dob,
        category=["B2", "B1", "F1"][i % 3],
        status_code="P" if i % 4 else "AD"[i % 8 // 4],
        stay_days=220 if i % 11 == 5 else 30 + (i * 11) % 120,
    )


def seed() -> None:
    LegacyCase.objects.bulk_create([_legacy_row(node, n) for node in NODES for n in range(1, PER_NODE + 1)])
    Watermark.objects.bulk_create([Watermark(node=node) for node in NODES])


@transaction.atomic
def reset() -> None:
    for model in (Outbox, Conflict, Quarantine, IdempotencyKey, Application, LegacyChange, LegacyCase, Watermark):
        model.objects.all().delete()
    seed()


def reference(node: str, case_no: int) -> str:
    return f"{node.upper()}-{case_no:05d}"


def parse(row: LegacyCase) -> dict:
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%Y%m%d"):
        try:
            born = datetime.strptime(row.dob_raw, fmt).date()
            break
        except ValueError:
            continue
    else:
        raise ValueError(f"unreadable birth date {row.dob_raw!r}")
    if "," in row.name_raw:
        family, given = (p.strip() for p in row.name_raw.split(",", 1))
    else:
        given, _, family = row.name_raw.rpartition(" ")
    if not given or not family:
        raise ValueError(f"unreadable name {row.name_raw!r}")
    return {
        "given_name": given.title(),
        "family_name": family.title(),
        "birth_date": born,
        "category": row.category,
        "status": STATUS[row.status_code],
        "stay_days": row.stay_days,
    }


def apply_row(row: LegacyCase) -> str:
    """Idempotent: a legacy version already applied is skipped, and an undelivered platform decision wins no race."""
    ref = reference(row.node, row.case_no)
    current = Application.objects.select_for_update().filter(reference=ref).first()
    if current and current.legacy_version == row.version:
        return "unchanged"
    try:
        fields = parse(row)
    except (ValueError, KeyError) as exc:
        Quarantine.objects.update_or_create(reference=ref, defaults={"reason": str(exc)})
        return "quarantined"
    Quarantine.objects.filter(reference=ref).delete()
    if current is None:
        Application.objects.create(reference=ref, legacy_version=row.version, **fields)
        return "inserted"
    pending = Outbox.objects.filter(application=current, delivered=False)
    if pending.exists() and fields["status"] != current.status:
        Conflict.objects.update_or_create(
            reference=ref, defaults={"platform_status": current.status, "legacy_status": fields["status"]}
        )
        return "conflict"
    for name, value in fields.items():
        setattr(current, name, value)
    current.legacy_version = row.version
    current.row_version += 1
    current.save()
    return "updated"


def _tally(outcomes: list[str]) -> dict:
    return {k: outcomes.count(k) for k in ("inserted", "updated", "unchanged", "conflict", "quarantined")}


@transaction.atomic
def backfill(batch: int = BATCH) -> dict:
    """One batch per node; the watermark commits with the rows, so a stopped run resumes where it was."""
    outcomes, progress = [], {}
    for mark in Watermark.objects.select_for_update().order_by("node"):
        rows = list(
            LegacyCase.objects.filter(node=mark.node, case_no__gt=mark.backfilled_to).order_by("case_no")[:batch]
        )
        outcomes += [apply_row(r) for r in rows]
        if rows:
            mark.backfilled_to = rows[-1].case_no
            mark.save(update_fields=["backfilled_to"])
        progress[mark.node] = LegacyCase.objects.filter(node=mark.node, case_no__gt=mark.backfilled_to).count()
    return {**_tally(outcomes), "remaining_per_node": progress}


@transaction.atomic
def catch_up(replay: bool = False) -> dict:
    """Read each node's change log past its watermark. `replay` rereads it all to show that nothing applies twice."""
    outcomes = []
    for mark in Watermark.objects.select_for_update().order_by("node"):
        changes = LegacyChange.objects.filter(node=mark.node, id__gt=0 if replay else mark.applied_seq).order_by("id")
        for case_no in dict.fromkeys(c.case_no for c in changes):
            outcomes.append(apply_row(LegacyCase.objects.get(node=mark.node, case_no=case_no)))
        if changes:
            mark.applied_seq = max(c.id for c in changes)
            mark.save(update_fields=["applied_seq"])
    return _tally(outcomes)


def legacy_write(node: str, case_no: int, **values) -> None:
    row = LegacyCase.objects.select_for_update().get(node=node, case_no=case_no)
    for name, value in values.items():
        setattr(row, name, value)
    row.version += 1
    row.save()
    LegacyChange.objects.create(node=node, case_no=case_no)


@transaction.atomic
def old_system_activity() -> dict:
    for node in NODES:
        legacy_write(node, 2, status_code="R")
        legacy_write(node, 3, stay_days=180)
    return {"changed": [reference(n, c) for n in NODES for c in (2, 3)]}


def evaluate(app: Application) -> tuple[str, list[str]]:
    age = (date(2026, 12, 1) - app.birth_date).days // 365
    reasons = []
    if app.stay_days > 180 and app.category != "F1":
        reasons.append(f"stay of {app.stay_days} days exceeds 180 for category {app.category}")
    if age < 18:
        reasons.append("applicant is a minor")
    return ("referred", reasons) if reasons else ("approved", ["meets the automated criteria"])


@transaction.atomic
def adjudicate(app_id: int) -> Application:
    app = Application.objects.select_for_update().get(id=app_id)
    app.status, app.decision_reasons = evaluate(app)
    app.row_version += 1
    app.save()
    if app.legacy_version is not None:
        Outbox.objects.create(application=app, status_code=CODE[app.status], expected_legacy_version=app.legacy_version)
    return app


def adjudicate_batch(limit: int = 10) -> dict:
    ids = list(Application.objects.filter(status="pending").order_by("id").values_list("id", flat=True)[:limit])
    done = [adjudicate(i) for i in ids]
    return {"decided": [{"reference": a.reference, "status": a.status} for a in done]}


@transaction.atomic
def race() -> dict:
    """A platform decision and an old-system edit on the same case, before either side has seen the other."""
    app = Application.objects.filter(status="pending", legacy_version__isnull=False).order_by("id").first()
    if app is None:
        return {"applied": False, "note": "no pending migrated case; reset to run it again"}
    app = adjudicate(app.id)
    node, case_no = app.reference.split("-")
    other = "D" if app.status != "denied" else "A"
    legacy_write(node.lower(), int(case_no), status_code=other)
    return {"applied": True, "reference": app.reference, "platform": app.status, "old_system": STATUS[other]}


@transaction.atomic
def deliver() -> dict:
    """Write-back to the old system, guarded by the legacy version the decision was made against."""
    sent, conflicts = [], []
    pending = Outbox.objects.select_for_update(skip_locked=True, of=("self",)).filter(delivered=False)
    for msg in pending.select_related("application").order_by("id"):
        app = msg.application
        node, case_no = app.reference.split("-")
        row = LegacyCase.objects.select_for_update().get(node=node.lower(), case_no=int(case_no))
        if row.version != msg.expected_legacy_version:
            Conflict.objects.update_or_create(
                reference=app.reference,
                defaults={"platform_status": app.status, "legacy_status": STATUS[row.status_code]},
            )
            conflicts.append(app.reference)
            continue
        legacy_write(node.lower(), int(case_no), status_code=msg.status_code)
        app.legacy_version = row.version + 1
        app.save(update_fields=["legacy_version"])
        msg.delivered = True
        msg.save(update_fields=["delivered"])
        sent.append(app.reference)
    return {"written_back": sent, "held_as_conflict": conflicts}


@transaction.atomic
def resolve_conflicts(winner: str) -> dict:
    done = []
    for c in Conflict.objects.all():
        node, case_no = c.reference.split("-")
        app = Application.objects.select_for_update().get(reference=c.reference)
        row = LegacyCase.objects.get(node=node.lower(), case_no=int(case_no))
        Outbox.objects.filter(application=app, delivered=False).delete()
        if winner == "platform":
            legacy_write(node.lower(), int(case_no), status_code=CODE[app.status])
        else:
            app.status, app.decision_reasons = STATUS[row.status_code], []
        app.legacy_version = LegacyCase.objects.get(pk=row.pk).version
        app.row_version += 1
        app.save()
        done.append(c.reference)
        c.delete()
    return {"resolved": done, "winner": winner}


@transaction.atomic
def repair_quarantined() -> dict:
    """A clerk corrects the unreadable value at the source; the change log carries it across."""
    fixed = []
    for q in Quarantine.objects.all():
        node, case_no = q.reference.split("-")
        legacy_write(node.lower(), int(case_no), dob_raw="1984-03-09")
        fixed.append(q.reference)
    return {"corrected_at_source": fixed}


def _digest(rows) -> str:
    return hashlib.sha256("\n".join("|".join(map(str, r)) for r in rows).encode()).hexdigest()[:12]


def verify() -> dict:
    """Compare field by field per node, then say whether the old system can be switched off."""
    nodes = []
    for mark in Watermark.objects.order_by("node"):
        old = []
        for row in LegacyCase.objects.filter(node=mark.node).order_by("case_no"):
            try:
                f = parse(row)
            except (ValueError, KeyError):
                continue
            old.append(
                (
                    reference(mark.node, row.case_no),
                    f["given_name"],
                    f["family_name"],
                    f["birth_date"],
                    f["status"],
                    f["stay_days"],
                )
            )
        new = list(
            Application.objects.filter(reference__startswith=mark.node.upper() + "-")
            .order_by("reference")
            .values_list("reference", "given_name", "family_name", "birth_date", "status", "stay_days")
        )
        nodes.append(
            {
                "node": mark.node,
                "old_rows": LegacyCase.objects.filter(node=mark.node).count(),
                "new_rows": len(new),
                "unapplied_changes": LegacyChange.objects.filter(node=mark.node, id__gt=mark.applied_seq).count(),
                "old_checksum": _digest(old),
                "new_checksum": _digest(new),
            }
        )
    blockers = []
    if any(n["old_rows"] != n["new_rows"] for n in nodes):
        blockers.append("row counts differ")
    if any(n["old_checksum"] != n["new_checksum"] for n in nodes):
        blockers.append("field checksums differ")
    if any(n["unapplied_changes"] for n in nodes):
        blockers.append("change log not caught up")
    for model, label in ((Quarantine, "rows in quarantine"), (Conflict, "open conflicts")):
        if model.objects.exists():
            blockers.append(f"{model.objects.count()} {label}")
    if Outbox.objects.filter(delivered=False).exists():
        blockers.append("decisions not yet written back")
    return {"nodes": nodes, "ready_to_cut_over": not blockers, "blockers": blockers}


def query_plan() -> dict:
    """The officer work queue with and without its partial index; the drop is rolled back."""
    sql = (
        "EXPLAIN (ANALYZE, BUFFERS, COSTS OFF) SELECT id, filed_at FROM queue_history "
        "WHERE office = 7 AND status = 'pending' ORDER BY filed_at LIMIT 20"
    )

    def plan(cur):
        cur.execute(sql)
        return [r[0] for r in cur.fetchall()]

    with transaction.atomic(), connection.cursor() as cur:
        with_index = plan(cur)
        sid = transaction.savepoint()
        cur.execute("DROP INDEX queue_history_pending")
        without_index = plan(cur)
        transaction.savepoint_rollback(sid)
    return {"rows": 60000, "with_partial_index": with_index, "without_index": without_index}
