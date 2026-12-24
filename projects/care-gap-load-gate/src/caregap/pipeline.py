"""Nightly claim load: stage, check, merge, rebuild the affected care gaps, publish or hold."""

import datetime as dt
import time
from contextlib import contextmanager

from django.db import connection, transaction

from . import feeds
from .models import AuditEntry, Batch, CareGap, CodeMap, StagedLine

AS_OF = dt.date(2026, 12, 22)
MEASURES = {
    "a1c": {"label": "A1c blood sugar test", "months": 6, "who": "p.diabetic"},
    "bp": {"label": "Blood pressure check", "months": 12, "who": "p.hypertensive"},
    "wellness": {"label": "Yearly wellness visit", "months": 12, "who": "true"},
}
LIMITS = {"volume": 0.70, "unmapped": 0.02, "unknown": 0.01, "swing": 0.03}

GAP_SELECT = " UNION ALL ".join(
    f"""
    SELECT p.id AS patient_id, '{key}' AS measure, max(c.service_date) AS last_done
      FROM caregap_patient p
      LEFT JOIN (caregap_claimline c JOIN caregap_codemap m ON m.source_code = c.source_code AND m.measure = '{key}')
        ON c.patient_id = p.id
     WHERE {spec["who"]} {{scope}}
     GROUP BY p.id
    HAVING max(c.service_date) IS NULL
        OR max(c.service_date) < DATE '{AS_OF.isoformat()}' - INTERVAL '{spec["months"]} months'
    """
    for key, spec in MEASURES.items()
)


@contextmanager
def single_writer():
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(4711)")
        yield


def rebuild_gaps(cur, patient_ids=None):
    """Rebuild the care list for the given patients, or for everyone when patient_ids is None."""
    if patient_ids is None:
        cur.execute("DELETE FROM caregap_caregap")
        cur.execute("INSERT INTO caregap_caregap (patient_id, measure, last_done) " + GAP_SELECT.format(scope=""))
        return
    cur.execute("DELETE FROM caregap_caregap WHERE patient_id = ANY(%s)", [patient_ids])
    cur.execute(
        "INSERT INTO caregap_caregap (patient_id, measure, last_done) " + GAP_SELECT.format(scope="AND p.id = ANY(%s)"),
        [patient_ids] * len(MEASURES),
    )


def gap_counts():
    counts = {key: 0 for key in MEASURES}
    with connection.cursor() as cur:
        cur.execute("SELECT measure, count(*) FROM caregap_caregap GROUP BY measure")
        counts.update(dict(cur.fetchall()))
    return counts


def typical_rows():
    sizes = sorted(
        Batch.objects.filter(status="published", rows_new__gt=0).order_by("-id").values_list("rows_received", flat=True)[:14]
    )
    return sizes[len(sizes) // 2] if sizes else 0


def _check(key, label, shown, limit, passed):
    return {"key": key, "label": label, "value": shown, "limit": limit, "passed": passed}


def _file_checks(cur, batch):
    typical = typical_rows()
    ratio = batch.rows_received / typical if typical else 1
    cur.execute(
        """
        SELECT count(*) FILTER (WHERE m.id IS NULL), count(*) FILTER (WHERE p.id IS NULL), count(*) FILTER (WHERE s.reversal)
          FROM caregap_stagedline s
          LEFT JOIN caregap_codemap m ON m.source_code = s.source_code
          LEFT JOIN caregap_patient p ON p.member_id = s.member_id
         WHERE s.batch_id = %s
        """,
        [batch.id],
    )
    unmapped, unknown, reversals = cur.fetchone()
    total = max(batch.rows_received, 1)
    return [
        _check("volume", "Rows against a typical night", f"{ratio:.0%}", f"at least {LIMITS['volume']:.0%}",
               ratio >= LIMITS["volume"]),
        _check("unmapped", "Rows with a visit code nobody mapped", f"{unmapped / total:.1%}",
               f"at most {LIMITS['unmapped']:.0%}", unmapped / total <= LIMITS["unmapped"]),
        _check("unknown", "Rows for a patient not on any roster", f"{unknown / total:.1%}",
               f"at most {LIMITS['unknown']:.0%}", unknown / total <= LIMITS["unknown"]),
        _check("reversal", "Cancelled (reversed) claim rows", str(reversals), "0", reversals == 0),
    ]


def _merge(cur, batch):
    cur.execute(
        """
        WITH added AS (
            INSERT INTO caregap_claimline (claim_key, patient_id, source_code, service_date, batch_id)
            SELECT s.claim_key, p.id, s.source_code, s.service_date, s.batch_id
              FROM caregap_stagedline s JOIN caregap_patient p ON p.member_id = s.member_id
             WHERE s.batch_id = %s AND NOT s.reversal
            ON CONFLICT (claim_key) DO NOTHING
            RETURNING patient_id
        )
        SELECT patient_id, count(*) FROM added GROUP BY patient_id
        """,
        [batch.id],
    )
    rows = cur.fetchall()
    return [patient for patient, _ in rows], sum(n for _, n in rows)


def _wrongly_listed(cur, batch):
    """Patients the list would show as overdue although an unmapped code in this file may be their visit."""
    cur.execute(
        """
        SELECT count(DISTINCT g.patient_id)
          FROM caregap_stagedline s
          JOIN caregap_patient p ON p.member_id = s.member_id
          JOIN caregap_caregap g ON g.patient_id = p.id AND g.measure = 'a1c'
         WHERE s.batch_id = %s AND NOT EXISTS (SELECT 1 FROM caregap_codemap m WHERE m.source_code = s.source_code)
        """,
        [batch.id],
    )
    return cur.fetchone()[0]


def _triage(cur, batch, failed):
    items = []
    if "unmapped" in failed:
        cur.execute(
            """
            SELECT s.source_code, count(*) FROM caregap_stagedline s
             WHERE s.batch_id = %s AND NOT EXISTS (SELECT 1 FROM caregap_codemap m WHERE m.source_code = s.source_code)
             GROUP BY 1 ORDER BY 2 DESC
            """,
            [batch.id],
        )
        for code, rows in cur.fetchall():
            items.append({"kind": "Configuration, no new code", "action": "map", "code": code,
                          "why": f"{rows} rows carry the code {code}, never seen before. The lab renamed its A1c test. "
                                 "One row in the code table fixes it."})
    if "volume" in failed:
        items.append({"kind": "Source fix, no new code", "action": "resend",
                      "why": "The file holds far fewer rows than a typical night and stops part way. Ask the health plan "
                             "to send it again."})
    if "reversal" in failed:
        items.append({"kind": "Code change needed", "action": "ticket",
                      "why": "The plan started cancelling claims and the loader has no rule for that. Counting them would "
                             "mark visits as done that were cancelled. Write the rule and its tests, then replay this file."})
    if "unknown" in failed:
        items.append({"kind": "Source fix, no new code", "action": "resend",
                      "why": "Many rows belong to patients on no roster. Load the current roster, then replay this file."})
    if "swing" in failed and not items:
        items.append({"kind": "Needs a person to look", "action": "resend",
                      "why": "The care list would jump more than usual and no other check explains it."})
    return items


def _process(batch, started):
    """Check the staged rows of a batch and publish it only if every check passes."""
    with connection.cursor() as cur:
        checks = _file_checks(cur, batch)
        before = gap_counts()
        savepoint = transaction.savepoint()
        patients, new_rows = _merge(cur, batch)
        rebuild_gaps(cur, patients)
        after = gap_counts()
        swing = max((after[k] - before[k]) / max(before[k], 1) for k in MEASURES)
        checks.append(
            _check("swing", "Largest rise in any care list", f"{max(swing, 0):.1%}", f"at most {LIMITS['swing']:.0%}",
                   swing <= LIMITS["swing"])
        )
        failed = {c["key"] for c in checks if not c["passed"]}
        batch.checks = checks
        if failed:
            batch.wrongly_listed = _wrongly_listed(cur, batch) if "unmapped" in failed else 0
            transaction.savepoint_rollback(savepoint)
            batch.status, batch.rows_new, batch.rows_duplicate = "held", 0, 0
            batch.triage = _triage(cur, batch, failed)
        else:
            transaction.savepoint_commit(savepoint)
            batch.status, batch.rows_new, batch.rows_duplicate = "published", new_rows, batch.rows_received - new_rows
            batch.triage, batch.wrongly_listed = [], 0
            StagedLine.objects.filter(batch=batch).delete()
    batch.duration_ms = int((time.monotonic() - started) * 1000)
    batch.save()
    AuditEntry.objects.create(text=f"Load {batch.id} {batch.file_name}: {batch.status}")
    return batch


def receive(scenario):
    with single_writer():
        started = time.monotonic()
        batch = Batch.objects.create(scenario=scenario, file_name=feeds.FILES[scenario][1])
        lines = feeds.build(scenario, batch.id)
        with connection.cursor() as cur, cur.copy(
            "COPY caregap_stagedline (batch_id, claim_key, member_id, source_code, service_date, reversal) FROM STDIN"
        ) as copy:
            for line in lines:
                copy.write_row((batch.id, *line))
        batch.rows_received = len(lines)
        _prune(batch)
        return _process(batch, started)


def _prune(current):
    """Visitors share the database, so keep only the newest held files."""
    old = Batch.objects.filter(status="held").exclude(id=current.id).order_by("-id").values_list("id", flat=True)[5:]
    Batch.objects.filter(id__in=list(old)).delete()


def map_code_and_replay(batch_id, code):
    with single_writer():
        batch = Batch.objects.get(id=batch_id, status="held")
        if not StagedLine.objects.filter(batch=batch, source_code=code).exists():
            raise Batch.DoesNotExist
        CodeMap.objects.get_or_create(source_code=code, defaults={"measure": "a1c", "added_in_demo": True})
        AuditEntry.objects.create(text=f"Mapped code {code} to the A1c test")
        with connection.cursor() as cur:
            rebuild_gaps(cur)
        return _process(batch, time.monotonic())


def close(batch_id, action):
    with single_writer():
        batch = Batch.objects.get(id=batch_id, status="held")
        batch.status = "rejected" if action == "resend" else "waiting"
        batch.note = (
            "Resend requested from the health plan."
            if action == "resend"
            else "Ticket opened: handle reversed claims, with tests, then replay."
        )
        batch.save()
        AuditEntry.objects.create(text=f"Load {batch.id}: {batch.note}")
        return batch


def reset():
    with single_writer():
        Batch.objects.filter(sample_history=False).delete()
        CodeMap.objects.filter(added_in_demo=True).delete()
        AuditEntry.objects.all().delete()
        with connection.cursor() as cur:
            rebuild_gaps(cur)


def compare_rebuilds():
    """Time a full rebuild against rebuilding only the patients in one night's file, and compare the rows."""
    result = {}
    with single_writer(), connection.cursor() as cur:
        savepoint = transaction.savepoint()
        cur.execute("SELECT array_agg(id) FROM (SELECT id FROM caregap_patient ORDER BY md5(member_id) LIMIT 300) x")
        patients = cur.fetchone()[0]
        started = time.monotonic()
        rebuild_gaps(cur)
        result["full_ms"] = int((time.monotonic() - started) * 1000)
        cur.execute("CREATE TEMP TABLE full_result ON COMMIT DROP AS SELECT patient_id, measure, last_done FROM caregap_caregap")
        started = time.monotonic()
        rebuild_gaps(cur, patients)
        result["incremental_ms"] = int((time.monotonic() - started) * 1000)
        cur.execute(
            """
            SELECT count(*) FROM (
              (SELECT patient_id, measure, last_done FROM caregap_caregap EXCEPT SELECT * FROM full_result)
              UNION ALL
              (SELECT * FROM full_result EXCEPT SELECT patient_id, measure, last_done FROM caregap_caregap)
            ) d
            """
        )
        result["differences"] = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM caregap_claimline")
        result["claim_lines"] = cur.fetchone()[0]
        result["patients"] = len(patients)
        transaction.savepoint_rollback(savepoint)
    return result


def open_gaps(practice_id, limit=40):
    qs = CareGap.objects.filter(patient__practice_id=practice_id)
    return qs.select_related("patient").order_by("measure", "last_done", "patient__member_id")[:limit]
