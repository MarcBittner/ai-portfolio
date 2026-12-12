import pytest
from fastapi.testclient import TestClient

from feature_platform import api
from feature_platform.engine import Platform
from feature_platform.workflow import run_pipeline, triage


@pytest.fixture
def client():
    api.platform = Platform()
    return TestClient(api.app)


def test_pipeline_rejects_each_defect_and_masks_pii():
    p = run_pipeline()
    reasons = {r["id"]: r["reason"].split(":")[0] for r in p["rejected"]}
    assert reasons == {"r03": "dedupe", "r06": "schema", "r08": "governance", "r11": "access"}
    assert p["loaded"] == 15 and len(p["clean"]) == 11 and p["pii_masked"] == 2
    texts = " ".join(r["text"] for r in p["clean"])
    assert "@" not in texts and "555-014" not in texts and "[email]" in texts and "[phone]" in texts


def test_workflow_completion_improves_after_release():
    p = Platform()
    before = triage(p, p.label_for_version)
    assert before["completion"] < 0.75 and before["scored"] == 11
    p.evaluate("v2")
    p.promote("v2")
    after = triage(p, p.label_for_version)
    assert after["completion"] > before["completion"]
    assert {x["version"] for x in after["routed"] if x["tenant"] == "pine-logistics"} == {"v1"}
    assert [t["step"] for t in after["trace"]] == ["pipeline", "classify", "route", "digest"]


def test_gate_includes_workflow_completion():
    p = Platform()
    names = {c["name"] for c in p.evaluate("v2")["checks"]}
    assert "agent workflow completion" in names
    assert not [c for c in p.evaluate("v1")["checks"] if c["name"] == "agent workflow completion"][0]["pass"]


def test_canary_needs_gate_then_rollback_restores():
    p = Platform()
    with pytest.raises(PermissionError):
        p.canary("v2", "delta-retail")
    p.evaluate("v2")
    p.canary("v2", "delta-retail")
    assert p.effective_version("delta-retail") == "v2" and p.production == "v1"
    p.promote("v2")
    assert p.rollback() == {"production": "v1"}
    assert p.versions["v2"]["status"] == "retired" and p.versions["v1"]["status"] == "production"
    assert [h["event"] for h in p.history] == ["initial production", "canary", "promoted (rolled back)", "rolled back"]
    with pytest.raises(ValueError):
        p.rollback()


def test_blocked_version_cannot_canary():
    p = Platform()
    p.evaluate("v3")
    with pytest.raises(PermissionError):
        p.canary("v3", "delta-retail")


def test_api_flow(client):
    assert client.get("/api/pipeline").json()["loaded"] == 15
    assert client.post("/api/workflow/run").json()["completion"] < 0.75
    assert client.post("/api/rollback").status_code == 409
    assert client.post("/api/versions/v2/canary/delta-retail").status_code == 403
    client.post("/api/versions/v2/gate")
    assert client.post("/api/versions/v2/canary/delta-retail").json()["effective"] == "v2"
    assert client.post("/api/versions/v2/canary/nobody").status_code == 404
    client.post("/api/versions/v2/promote")
    assert client.post("/api/rollback").json() == {"production": "v1"}
    assert [h["event"] for h in client.get("/api/state").json()["history"]][-1] == "rolled back"
