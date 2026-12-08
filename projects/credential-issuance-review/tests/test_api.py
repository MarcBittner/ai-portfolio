from fastapi.testclient import TestClient

from credential_review import explain, llm
from credential_review.api import app

c = TestClient(app)


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "credential-issuance-review" in c.get("/").text


def test_customers_listed():
    d = c.get("/api/customers").json()
    assert [x["id"] for x in d["customers"]] == ["motor-vehicles", "licensing-board", "workforce-agency"]


def test_generate_clean_and_broken():
    assert post("/api/generate", customer="motor-vehicles").json()["ready"] is True
    r = post("/api/generate", customer="workforce-agency").json()
    assert r["ready"] is False and len(r["violations"]) == 8


def test_diagnose_names_root_cause_offline():
    r = post("/api/diagnose", customer="workforce-agency").json()
    assert r["causes"][0]["knob"] == "date_format"
    assert r["explanation"]["source"].startswith("offline rules")


def test_fixall_and_patches_validated():
    assert post("/api/fixall", customer="workforce-agency").json()["ready"] is True
    assert post("/api/generate", customer="workforce-agency", patches={"evil": 1}).status_code == 400
    assert post("/api/generate", customer="nobody").status_code == 404


def test_validate_pasted():
    r = post("/api/validate", text='{"type":["VerifiableCredential"]}').json()
    assert not r["ready"] and r["kind"] == "vc"
    assert post("/api/validate", text="[1]").status_code == 400
    assert post("/api/validate", text="{").status_code == 400


def test_analyze_plan():
    r = post("/api/analyze", customer="workforce-agency").json()
    assert r["total_weeks"] == 9 and r["brief"]["source"].startswith("offline rules")


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True


def test_explanation_rejects_invented_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("It affects 9999 records.", "free", "m"))
    r = explain.explain_diagnosis([{"cause": "x", "count": 2, "note": "", "plain": "y"}], True)
    assert r["source"].startswith("offline rules (model output rejected")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Two findings, fix first.", "free", "m"))
    assert explain.explain_diagnosis([{"cause": "x", "count": 2, "note": "", "plain": "y"}], True)["source"] == "m"


def test_limit_reached_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    assert "limit reached" in explain.explain_plan(
        {"total_weeks": 3, "workstreams": [], "risks": []}, True)["source"]


