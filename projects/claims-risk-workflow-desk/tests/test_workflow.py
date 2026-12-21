import copy

from claimsdesk.audit import AuditLog, verify_entries
from claimsdesk.data import FEED_BATCH, SEED_CLAIMS
from claimsdesk.workflow import Desk, validate_record


def test_validate_record_reports_missing_and_wrong_types():
    assert validate_record(SEED_CLAIMS[0]) == []
    problems = validate_record({"id": "X-1", "projected_medical": "lots"})
    assert "missing claimant" in problems
    assert "missing note" in problems
    assert "projected_medical is not a number" in problems
    broken_feed = [r for r in FEED_BATCH if r["id"] == "CLM-2064"][0]
    assert validate_record(broken_feed) == ["missing projected_medical"]


def test_feed_job_runs_all_stages_and_dead_letters_bad_row():
    desk = Desk(pace=0.0, start_worker=False)
    job, created = desk.submit_feed("test-key", copy.deepcopy(FEED_BATCH))
    assert created is True
    assert job["status"] == "queued"
    desk.process_job(job["id"])
    done = desk.get_job(job["id"])
    assert done["status"] == "completed"
    assert done["progress"] == 100
    assert [s["name"] for s in done["stages"]] == ["receive", "validate", "enrich", "score", "route"]
    assert all(s["status"] == "done" for s in done["stages"])
    assert len(done["items"]) == 3
    assert [d["claim_id"] for d in done["dead_letters"]] == ["CLM-2064"]
    assert "missing projected_medical" in done["dead_letters"][0]["reason"]
    assert len(done["outbox"]) == 3
    assert all(e["type"] == "claim.risk.scored" for e in done["outbox"])
    types = [e["type"] for e in done["events"]]
    assert "job.started" in types and "job.completed" in types
    assert "claim.enrich_retry" in types
    assert "record.dead_lettered" in types
    assert "stage.route.completed" in types
    assert [e["seq"] for e in done["events"]] == list(range(1, len(done["events"]) + 1))


def test_feed_job_is_idempotent_per_key():
    desk = Desk(pace=0.0, start_worker=False)
    first, created_first = desk.submit_feed("same-key", copy.deepcopy(FEED_BATCH))
    second, created_second = desk.submit_feed("same-key", copy.deepcopy(FEED_BATCH))
    other, created_other = desk.submit_feed("other-key", copy.deepcopy(FEED_BATCH))
    assert created_first is True and created_second is False and created_other is True
    assert first["id"] == second["id"] != other["id"]


def test_ingested_claims_join_the_desk_with_rule_signals():
    desk = Desk(pace=0.0, start_worker=False)
    job, _ = desk.submit_feed("ingest", copy.deepcopy(FEED_BATCH))
    desk.process_job(job["id"])
    ids = [c["id"] for c in desk.list_claims()]
    assert "CLM-2061" in ids and "CLM-2063" in ids and "CLM-2064" not in ids
    detail = desk.claim_detail("CLM-2061")
    assert detail["extraction"]["accepted"]
    codes = {s["code"] for s in detail["extraction"]["accepted"]}
    assert "specialist_or_mri" in codes
    assert any(d["source"] == "rules" for d in detail["risk"]["drivers"])
    assert "555-0163" not in desk.claim_detail("CLM-2063")["note_redacted"]


def test_decision_override_updates_queue_and_audit():
    desk = Desk(pace=0.0, start_worker=False)
    assert desk.record_decision("CLM-2041", "bogus", "routine", "lee") is None
    assert desk.record_decision("CLM-2041", "override", "not-an-action", "lee") is None
    record = desk.record_decision("CLM-2041", "override", "adjuster_review_5d", "lee", "waiting on records")
    assert record["action"] == "adjuster_review_5d"
    summary = desk.claim_summary("CLM-2041")
    assert summary["reviewed"] is True
    assert summary["action_label"] == "Adjuster review within 5 days"
    queue_row = [r for r in desk.intervention_queue() if r["claim_id"] == "CLM-2041"][0]
    assert queue_row["decision"] == "override" and queue_row["reviewer"] == "lee"
    kinds = [e["kind"] for e in desk.audit.entries()]
    assert "claim.decision" in kinds
    assert desk.audit.verify()


def test_audit_chain_detects_tampering():
    audit = AuditLog()
    audit.add("one", {"n": 1})
    audit.add("two", {"n": 2})
    entries = audit.entries()
    assert len(entries) == 2 and entries[1]["prev"] == entries[0]["hash"]
    assert verify_entries(entries)
    tampered = copy.deepcopy(entries)
    tampered[1]["detail"]["n"] = 99
    assert not verify_entries(tampered)
    assert not verify_entries(entries[:-1] + [{**entries[-1], "prev": "f" * 64}])
