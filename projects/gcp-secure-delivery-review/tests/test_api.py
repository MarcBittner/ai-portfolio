import pytest
from fastapi.testclient import TestClient

from gcp_foundation import explain, llm
from gcp_foundation.api import app

c = TestClient(app)
RESTRICT = "net:restrict:allow-pg-any"
CLOSE = "net:close:allow-pg-any"


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "GCP secure delivery review" in c.get("/").text


def test_analyze_lists_five_findings():
    r = post("/api/analyze").json()
    assert len(r["findings"]) == 5 and r["summary"]["metrics"]["drifted"] == 14


def test_apply_without_approval_is_refused():
    r = post("/api/apply", change="ci:harden:deploy-prod", session="t-noapprove")
    assert r.status_code == 409
    assert c.get("/api/audit?session=t-noapprove").json()["audit"][0]["action"] == "refused"


def test_blocked_change_cannot_be_approved():
    r = post("/api/approve", change=CLOSE, session="t-blocked")
    assert r.status_code == 422 and "1,420" in r.json()["detail"]
    assert c.get("/api/audit?session=t-blocked").json()["audit"][0]["action"] == "refused"


def test_approve_apply_audit_flow_recomputes():
    assert post("/api/approve", change=RESTRICT, session="t-flow").status_code == 200
    r = post("/api/apply", change=RESTRICT, session="t-flow").json()
    assert r["before"]["open_ingress"] == 1 and r["after"]["open_ingress"] == 0
    assert r["applied"] == [RESTRICT]
    acts = [e["action"] for e in c.get("/api/audit?session=t-flow").json()["audit"]]
    assert acts == ["approved", "applied (simulated)"]
    left = post("/api/analyze", applied=r["applied"]).json()["findings"]
    assert len(left) == 4


def test_unknown_change_is_404_and_bad_state_400():
    assert post("/api/approve", change="net:close:allow-ssh-iap").status_code == 404
    assert post("/api/analyze", applied=["bogus"]).status_code == 400


def test_review_endpoint():
    r = post("/api/review", sample="open-db").json()
    assert r["verdict"] == "block" and "Held by policy" in r["explanation"]["text"]
    assert r["explanation"]["source"].startswith("offline rules")
    assert post("/api/review", sample="nope").status_code == 404
    assert post("/api/review", plan="  ").status_code == 400


def test_evidence_endpoint_changes_with_state():
    a = post("/api/evidence", applied=[]).json()["controls"]
    b = post("/api/evidence", applied=[RESTRICT]).json()["controls"]
    assert next(x for x in a if x["control"] == "CC6.6")["status"] == "fail"
    assert next(x for x in b if x["control"] == "CC6.6")["status"] == "pass"


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True


class Reply:
    def __init__(self, text, tier="free", label=""):
        self.text, self.tier, self.label = text, tier, label


def test_model_text_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply("This drops 9999 connections."))
    rec = post("/api/analyze").json()["findings"][0]
    out = explain.explain(rec, True)
    assert out["text"] == rec["rationale"] and "rejected" in out["source"]


def test_model_text_with_computed_numbers_is_kept_and_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply("Drops 1,420 partner connections.", "fallback", "small CPU model"))
    rec = post("/api/analyze").json()["findings"][0]
    out = explain.explain(rec, True)
    assert out["text"].startswith("Drops 1,420") and out["source"] == "small CPU model"


def test_no_gateway_means_offline_label(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    rec = post("/api/analyze").json()["findings"][0]
    assert explain.explain(rec, True)["source"] == "offline rules (no model answered)"


@pytest.mark.parametrize("n", ["x" * 200])
def test_overlong_change_rejected(n):
    assert post("/api/approve", change=n).status_code == 422
