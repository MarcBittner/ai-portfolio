from fastapi.testclient import TestClient

from gkdesk.api import app

client = TestClient(app)


def setup_function():
    client.post("/api/reset")


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "governed-knowledge-desk" in client.get("/").text


def test_overview_has_owner_review_and_conflicts():
    o = client.get("/api/overview").json()
    assert all(s["owner"] and s["review"] for s in o["sources"])
    assert any(s["overdue"] for s in o["sources"])
    assert {c["fact"] for c in o["conflicts"]} == {"retention", "refund window"}


def test_run_approve_flow_and_audit():
    r = client.post("/api/run", json={"ticket": "T1"}).json()
    assert client.post("/api/write-without-approval", json={"item": r["id"]}).json()["result"].startswith("zendesk.reply writes")
    assert client.post("/api/approve", json={"item": r["id"], "approver": "Support lead"}).json()["status"] == "approved"
    assert client.post("/api/approve", json={"item": r["id"]}).status_code == 409
    a = client.get("/api/audit").json()
    assert a["verify"]["intact"] and any(e["action"] == "write" for e in a["entries"])
    assert client.get("/api/queue").json()["effects"][0]["approved_by"] == "Support lead"


def test_unknowns_404():
    assert client.post("/api/run", json={"ticket": "T99"}).status_code == 404
    assert client.post("/api/approve", json={"item": "R99"}).status_code == 404
    assert client.post("/api/change", json={"scenario": "x"}).status_code == 404
    assert client.post("/api/metric", json={"question": "issued in november", "role": "boss"}).status_code == 404


def test_sql_and_metric():
    assert client.post("/api/sql", json={"sql": "DROP TABLE raw_certificates"}).json()["status"] == "refused"
    m = client.post("/api/metric", json={"question": "certificates issued in November"}).json()
    assert m["status"] == "answer" and "502,600" in m["text"]


def test_eval_endpoint_and_tamper():
    assert client.post("/api/eval", json={}).json()["gate_pass"] is True
    assert client.post("/api/eval", json={"permissions": False}).json()["gate_pass"] is False
    client.post("/api/run", json={"ticket": "T2"})
    assert client.post("/api/audit/tamper").json()["verify_on_edited_copy"]["intact"] is False


def test_model_draft_offline_keeps_rule_draft():
    r = client.post("/api/run", json={"ticket": "T1"}).json()
    d = client.post("/api/model-draft", json={"item": r["id"]}).json()
    assert d["draft"] == r["draft"] and "rule-based" in d["label"]
