from fastapi.testclient import TestClient

from ikeval.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "institutional-knowledge-eval-builder" in client.get("/").text


def test_build_clean_and_broken():
    assert client.post("/api/build", json={"customer": "harbor"}).json()["ready"] is True
    b = client.post("/api/build", json={"customer": "labs"}).json()
    assert b["ready"] is False and b["conflicts"] and b["quarantined"]


def test_iterate_has_report_with_sources():
    d = client.post("/api/iterate", json={"customer": "labs"}).json()
    assert d["scores"]["v3"]["accuracy"] > d["scores"]["v2"]["accuracy"]
    assert "DRAFT" in d["report"] and "SB.1" in d["report"] and "superseded" in d["report"]
    assert any(r["sources"] == ["SA"] for r in d["risks"])


def test_unknown_customer():
    assert client.post("/api/build", json={"customer": "nope"}).status_code == 404
    assert client.post("/api/propose", json={"customer": "labs", "section": "ZZ.1"}).status_code == 404


def test_eval_gate_passes():
    e = client.get("/api/eval").json()
    assert e["gate_pass"] is True and e["accuracy"]["v1"] < e["accuracy"]["v2"] < e["accuracy"]["v3"]


def test_platform_feedback():
    p = client.get("/api/platform").json()
    assert any(x["recurring"] for x in p)


def test_custom_document():
    text = "Requests must be answered within 3 business days.\n\nRefunds above $200 require approval by the finance lead."
    d = client.post("/api/custom", json={"text": text}).json()
    answers = {i["answer"] for i in d["built"]["items"]}
    assert {"3 business days", "$200", "finance lead"} <= answers
    assert client.post("/api/custom", json={"text": "short"}).status_code == 422


def test_model_calls_stay_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = client.post("/api/model-run", json={"customer": "labs", "item_id": "labs-08"}).json()
    assert d["gateway"] is False and d["result"]["source"].startswith("offline") and d["result"]["accepted"] is False
    assert client.post("/api/model-run", json={"customer": "labs", "item_id": "labs-01"}).status_code == 404
    p = client.post("/api/propose", json={"customer": "labs", "section": "SB.2"}).json()
    assert p["accepted"] is None and p["reasons"] == ["no model answered"]
