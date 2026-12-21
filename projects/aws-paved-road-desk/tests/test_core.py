import pytest
from fastapi.testclient import TestClient

from paveroad import audit, pipeline, rules, scaffold, slo
from paveroad.api import app
from paveroad.samples import plan_for

client = TestClient(app)


def test_paved_road_service_passes_and_shortcuts_are_blocked():
    assert rules.review(plan_for("new_service"))["verdict"] == "ready"
    rule_ids = {f["rule"] for f in rules.review(plan_for("shortcut_db"))["findings"]}
    assert {"DB-ENCRYPT", "DB-PUBLIC", "DB-BACKUP", "TAGS"} <= rule_ids
    assert {f["rule"] for f in rules.review(plan_for("debug_ssh"))["findings"]} == {"SG-OPEN"}
    assert {f["rule"] for f in rules.review(plan_for("cut_logs"))["findings"]} == {"LOG-RETENTION"}


def test_empty_plan_is_rejected():
    assert client.post("/api/review", json={"plan": {}}).status_code == 422


def test_only_a_person_approves_a_ready_plan_and_the_log_chains():
    ok = plan_for("new_service")
    for name in ("", "Claude", "deploy-bot"):
        assert client.post("/api/approve", json={"plan": ok, "approver": name}).json()["approved"] is False
    assert client.post("/api/approve", json={"plan": ok, "approver": "Sam"}).json()["approved"] is True
    assert client.post("/api/approve", json={"plan": plan_for("debug_ssh"), "approver": "Sam"}).json()["approved"] is False
    log = client.get("/api/audit").json()
    assert log["intact"] is True
    tampered = [dict(e) for e in audit.LOG]
    tampered[0]["who"] = "someone else"
    assert audit.intact(tampered) is False


def test_burn_rate_pages_on_a_bad_deploy_but_not_on_a_blip_or_healthy():
    assert slo.evaluate("bad_deploy")["action"] == "page"
    assert slo.evaluate("slow_leak")["action"] in {"page", "ticket"}
    assert slo.evaluate("blip")["action"] == "none"
    assert slo.evaluate("healthy")["action"] == "none"


def test_pipeline_stops_at_the_failing_stage():
    assert pipeline.run("ok")["outcome"] == "promoted"
    bad = pipeline.run("bad_infra")
    assert bad["outcome"] == "stopped at policy checks"
    assert [s["status"] for s in bad["stages"] if s["stage"] in {"canary deploy", "promote"}] == ["skipped", "skipped"]
    assert pipeline.run("bad_canary")["outcome"] == "stopped at verify SLO"
    with pytest.raises(KeyError):
        pipeline.run("nope")


def test_scaffold_renders_checked_files_and_refuses_admin_access():
    out = scaffold.render(scaffold.read_request("a go checkout service called pay-intent with a postgres database, give it admin access"))
    assert out["spec"]["language"] == "go" and out["spec"]["slo"] == 0.9995
    assert "encrypted = true" in out["files"]["main.tf"]
    assert out["notes"]
    assert client.post("/api/scaffold", json={"text": "service called X!"}).status_code == 422
