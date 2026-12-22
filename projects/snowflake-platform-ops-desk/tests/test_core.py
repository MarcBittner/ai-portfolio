import pytest
from fastapi.testclient import TestClient

from snowdesk import api, domain, engine, llm

client = TestClient(api.app)
BY_ID = {s["id"]: s for s in domain.SCENARIOS}


def codes(kind, artifact):
    return {f["code"] for f in domain.check(kind, artifact)}


@pytest.mark.parametrize("scn", domain.SCENARIOS, ids=lambda s: s["id"])
def test_findings_match_labels(scn):
    assert codes(scn["kind"], scn["artifact"]) == set(scn["expect"])


@pytest.mark.parametrize("scn", domain.SCENARIOS, ids=lambda s: s["id"])
def test_rule_fixes_leave_clean(scn):
    fixed = scn["artifact"]
    for f in domain.check(scn["kind"], fixed):
        fixed = domain.apply_fix(scn["kind"], fixed, f["code"])
    assert domain.check(scn["kind"], fixed) == []


def test_eval_gate_passes():
    assert engine.evaluate()["gate"] == "pass"


def test_validate_plan_rejects_invented_codes():
    ok, bad = engine.validate_plan("no_mfa, drop_everything, NO_MFA", {"no_mfa"})
    assert ok == ["no_mfa"] and bad == ["drop_everything"]


def test_comment_in_spec_does_not_silence_audit():
    assert "unmasked_phi.patients.dob" in codes("account", BY_ID["acct-open"]["artifact"])


def test_backfill_is_a_merge_for_the_short_day_only():
    scn = BY_ID["repl-gap"]
    sql = domain.render_sql("replication", scn["artifact"], ["missing_rows.2026-12-15"])
    assert "MERGE INTO RAW.CLAIMS" in sql and "2026-12-15" in sql and "2026-12-14" not in sql


def test_duplicate_day_gets_dedupe_not_merge():
    sql = domain.sql_for("replication", BY_ID["repl-mess"]["artifact"], "extra_rows.2026-12-14")
    assert "QUALIFY ROW_NUMBER()" in sql and "MERGE" not in sql


def test_pr_fix_rewrites_only_the_flagged_line():
    scn = BY_ID["pr-risky"]
    fixed = domain.apply_fix("pr", scn["artifact"], "grant_all.1")
    assert "GRANT SELECT ON ALL TABLES IN DATABASE claims TO ROLE analyst" in fixed
    assert "ACCOUNTADMIN" in fixed


def test_unparseable_is_reported_not_crashed():
    assert codes("account", "no sections here") == {"unparseable"}


def test_run_without_gateway_uses_rule_table(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = engine.run("pr", BY_ID["pr-risky"]["artifact"])
    assert not r["ai"]["available"] and r["fallback"] and r["after"] == []
    assert r["sql"].count("-- change") == 5


def test_clean_scenario_has_no_findings_and_no_sql():
    r = engine.run("account", BY_ID["acct-clean"]["artifact"])
    assert r["findings"] == [] and r["sql"] == ""


def test_api_paths():
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/api/meta").json()["scenarios"]) == len(domain.SCENARIOS)
    r = client.post("/api/run", json={"kind": "replication", "artifact": BY_ID["repl-gap"]["artifact"]})
    assert r.status_code == 200 and r.json()["after"] == []
    assert client.post("/api/run", json={"kind": "nope", "artifact": "x"}).status_code == 404
    assert client.post("/api/run", json={"kind": "pr", "artifact": " "}).status_code == 422


@pytest.mark.parametrize("tier,note", [
    ("fallback", "Please sort and prioritize the fixes based on the severity or complexity."),
    ("free", "The data was delayed. The missing rows have been backfilled."),
])
def test_note_never_claims_work_or_echoes_the_prompt(monkeypatch, tier, note):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": f"PLAN: \nNOTE: {note}", "tier": tier, "model": "m", "label": "l"})
    for scn in domain.SCENARIOS:
        if not scn["expect"]:
            continue
        ai = engine.run(scn["kind"], scn["artifact"])["ai"]
        assert ai["note_source"] == "code" and note not in ai["note"]
        assert not engine.DONE_CLAIM.search(ai["note"]), ai["note"]
