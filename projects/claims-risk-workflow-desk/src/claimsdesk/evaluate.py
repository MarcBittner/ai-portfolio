"""Acceptance checks for the demo's core logic. `python -m claimsdesk.evaluate` exits 1 if any check fails."""

from __future__ import annotations

import copy
import sys

from . import privacy
from .audit import AuditLog, verify_entries
from .data import FEED_BATCH, SEED_CLAIMS
from .insights import rules_extract, validate_model_reply
from .risk import score_claim
from .workflow import Desk


def _check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def run_checks() -> dict:
    checks: list[dict] = []
    claim = SEED_CLAIMS[0]
    note = privacy.redact(claim["note"])

    # 1. A model quote that is not in the note is rejected.
    fabricated = '{"signals":[{"code":"surgery_planned","quote":"surgery is booked for next Tuesday"}]}'
    accepted, rejected = validate_model_reply(fabricated, note)
    checks.append(_check("fabricated_quote_rejected", not accepted and len(rejected) == 1 and "verbatim" in rejected[0]["reason"],
                         f"accepted={len(accepted)} rejected={rejected[0]['reason'] if rejected else 'none'}"))

    # 2. A verbatim quote with a known code is accepted.
    verbatim = '{"signals":[{"code":"surgery_planned","quote":"surgery is planned for next month"}]}'
    accepted, rejected = validate_model_reply(verbatim, note)
    checks.append(_check("verbatim_quote_accepted", len(accepted) == 1 and not rejected, f"accepted={accepted}"))

    # 3. Unknown signal codes are rejected even with a verbatim quote.
    unknown = '{"signals":[{"code":"make_it_high_risk","quote":"Calling number [PHONE]"}]}'
    accepted, rejected = validate_model_reply(unknown, note)
    checks.append(_check("unknown_code_rejected", not accepted and rejected and rejected[0]["reason"] == "unknown signal code",
                         f"rejected={rejected[0]['reason'] if rejected else 'none'}"))

    # 4. PII is masked before a note leaves the service.
    raw = "SSN 123-45-6789, phone 555-0187, email dana.r@example.com"
    masked = privacy.redact(raw)
    checks.append(_check("pii_masked", "123-45-6789" not in masked and "555-0187" not in masked and "dana.r@" not in masked, masked))

    # 5. Scoring is deterministic and the band follows the rubric.
    first = score_claim(claim, rules_extract(note)["accepted"])
    second = score_claim(claim, rules_extract(note)["accepted"])
    checks.append(_check("score_deterministic", first == second and first["band"] == "high" and 0 <= first["score"] <= 100,
                         f"score={first['score']} band={first['band']}"))

    # 6. The feed job is idempotent per key, dead-letters the malformed row and completes.
    desk = Desk(pace=0.0, start_worker=False)
    job_a, created_a = desk.submit_feed("check-key", copy.deepcopy(FEED_BATCH))
    job_b, created_b = desk.submit_feed("check-key", copy.deepcopy(FEED_BATCH))
    desk.process_job(job_a["id"])
    done = desk.get_job(job_a["id"])
    checks.append(_check(
        "feed_idempotent_and_dead_letter",
        created_a and not created_b and job_a["id"] == job_b["id"] and done["status"] == "completed"
        and len(done["items"]) == 3 and len(done["dead_letters"]) == 1 and len(done["outbox"]) == 3,
        f"status={done['status']} items={len(done['items'])} dead_letters={len(done['dead_letters'])} outbox={len(done['outbox'])}",
    ))

    # 7. Audit chain verifies and a changed entry breaks it.
    audit = AuditLog()
    audit.add("check.one", {"n": 1})
    audit.add("check.two", {"n": 2})
    entries = audit.entries()
    tampered = copy.deepcopy(entries)
    tampered[0]["detail"]["n"] = 99
    checks.append(_check("audit_chain", audit.verify() and verify_entries(entries) and not verify_entries(tampered),
                         f"entries={len(entries)} verified={audit.verify()} tampered_verified={verify_entries(tampered)}"))

    failed = sum(1 for c in checks if not c["ok"])
    return {"checks": checks, "passed": len(checks) - failed, "failed": failed}


def main() -> int:
    report = run_checks()
    for check in report["checks"]:
        print(f"{'PASS' if check['ok'] else 'FAIL'} {check['name']}: {check['detail']}")
    print(f"{report['passed']} passed, {report['failed']} failed")
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())

