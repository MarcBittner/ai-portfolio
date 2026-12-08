import pytest
from fastapi.testclient import TestClient

from storage_advisor import explain, llm
from storage_advisor.api import app

c = TestClient(app)


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "training-storage-advisor" in c.get("/").text


def test_analyze_lists_five_findings():
    r = post("/api/analyze").json()
    assert len(r["findings"]) == 5 and r["summary"]["idle_usd_day"] == 20032.24


def test_apply_without_approval_is_refused():
    r = post("/api/apply", change="demote:eval-archive-2025", session="t-noapprove")
    assert r.status_code == 409
    assert c.get("/api/audit?session=t-noapprove").json()["audit"][0]["action"] == "refused"


def test_blocked_change_cannot_be_approved():
    r = post("/api/approve", change="promote:web-text-v3:64:vast", session="t-block")
    assert r.status_code == 422 and "64 TB" in r.json()["detail"]


def test_approve_then_apply_then_state_changes():
    s = "t-flow"
    assert post("/api/approve", change="demote:eval-archive-2025", session=s).status_code == 200
    r = post("/api/apply", change="demote:eval-archive-2025", session=s).json()
    assert r["applied"] == ["demote:eval-archive-2025"]
    assert r["after"]["storage_usd_month"] == pytest.approx(r["before"]["storage_usd_month"] - 1800)
    assert post("/api/apply", change="demote:eval-archive-2025", session=s).status_code == 409
    acts = [e["action"] for e in c.get("/api/audit?session=" + s).json()["audit"]]
    assert acts == ["approved", "applied (simulated)", "refused"]


def test_unknown_change_rejected():
    assert post("/api/state", applied=["nope:x"]).status_code == 400
    assert post("/api/approve", change="demote:code-corpus-v2", session="t-x").status_code == 404


def test_retention_endpoint():
    r = post("/api/retention", checkpoint="pretrain-llm-a", keep_last=3, keep_every=6).json()
    assert r["result"]["retained"] == 18 and r["result"]["retained_tb"] == 15.12
    assert post("/api/retention", checkpoint="pretrain-llm-a", all=True).json()["result"]["retained"] == 96


def test_custom_dataset_advice():
    r = post("/api/advise-dataset", size_tb=30, tier="ceph", avg_file_kb=262144,
             last_access_days=2, demand_gbps=30).json()
    assert r["stall"] == pytest.approx(0.6, abs=0.01)
    assert r["findings"] and r["findings"][0]["kind"] == "promote_starved"
    ok = post("/api/advise-dataset", size_tb=30, tier="ceph", avg_file_kb=262144,
              last_access_days=2, demand_gbps=5).json()
    assert ok["findings"] == []


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True


def test_explain_validator_rejects_invented_numbers():
    rec = post("/api/analyze").json()["findings"][2]
    allowed = explain.allowed_numbers(rec)
    assert explain.valid(rec["rationale"], allowed)
    assert not explain.valid("This saves $999,999 per month.", allowed)
    assert not explain.valid("No numbers here.", allowed)


def test_explain_labels_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = post("/api/explain", change="demote:eval-archive-2025", use_llm=True).json()
    assert r["source"].startswith("offline rules")


def test_explain_uses_valid_model_reply_and_labels_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    seen = {}

    def fake(system, prompt, visitor="", max_tokens=400):
        seen["p"] = prompt
        return llm.Reply("It saves $1,800 per month on 48 TB idle for 210 days.", "fallback", "small CPU model")

    monkeypatch.setattr(llm, "chat", fake)
    r = post("/api/explain", change="demote:eval-archive-2025", use_llm=True).json()
    assert r["text"].startswith("It saves") and r["source"] == "small CPU model"
    assert "Facts:" in seen["p"]


def test_explain_rejects_model_reply_with_new_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Saves $77,777 monthly.", "free", "free model"))
    r = post("/api/explain", change="demote:eval-archive-2025", use_llm=True).json()
    assert "$1,800" in r["text"] and "rejected" in r["source"]
