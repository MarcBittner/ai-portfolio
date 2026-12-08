import pytest
from fastapi.testclient import TestClient

from platform_ops import explain, llm
from platform_ops.api import app

c = TestClient(app)
BIG = "reconcile:go-backend:18"
SMALL = "reconcile:go-backend:9"


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "dev-environment-platform-ops" in c.get("/").text


def test_analyze_lists_five_findings():
    r = post("/api/analyze").json()
    assert len(r["findings"]) == 5 and r["summary"]["metrics"]["drifted"] == 18


def test_apply_without_approval_is_refused():
    r = post("/api/apply", change="release:harden", session="t-noapprove")
    assert r.status_code == 409
    assert c.get("/api/audit?session=t-noapprove").json()["audit"][0]["action"] == "refused"


def test_blocked_change_cannot_be_approved():
    r = post("/api/approve", change=BIG, session="t-block")
    assert r.status_code == 422 and "limit 12" in r.json()["detail"]
    assert c.get("/api/audit?session=t-block").json()["audit"][0]["action"] == "refused"


def test_approve_then_apply_then_state_changes():
    s = "t-flow"
    assert post("/api/approve", change=SMALL, session=s).status_code == 200
    r = post("/api/apply", change=SMALL, session=s).json()
    assert r["applied"] == [SMALL] and r["before"]["drifted"] == 18 and r["after"]["drifted"] == 9
    assert post("/api/apply", change=SMALL, session=s).status_code == 409
    nxt = post("/api/analyze", applied=r["applied"]).json()["findings"]
    assert any(f["id"] == "reconcile:go-backend:9" and not f["blast"]["blocked"] for f in nxt)
    acts = [e["action"] for e in c.get("/api/audit?session=" + s).json()["audit"]]
    assert acts == ["approved", "applied (simulated)", "refused"]


def test_unknown_change_rejected():
    assert post("/api/state", applied=["nope:x"]).status_code == 400
    assert post("/api/approve", change="autostop:web-frontend:4", session="t-x").status_code == 404


def test_diagnose_sample_and_pasted():
    r = post("/api/diagnose", sample="ds-03").json()
    assert r["cause"] == "image_pull_rate_limit" and r["explanation"]["source"].startswith("offline rules")
    own = post("/api/diagnose", logs="x\nkubelet: Container main terminated: OOMKilled\n").json()
    assert own["cause"] == "oom_killed" and own["evidence"][0]["line"] == 2
    assert post("/api/diagnose").status_code == 400
    assert post("/api/diagnose", sample="nope").status_code == 404


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True


def test_explain_validator_rejects_invented_numbers():
    rec = post("/api/analyze").json()["findings"][1]
    allowed = explain.allowed_numbers(rec)
    assert explain.valid(rec["rationale"], allowed)
    assert not explain.valid("This saves $999,999 per month.", allowed)
    assert not explain.valid("No numbers here.", allowed)


def test_explain_labels_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = post("/api/explain", change="release:harden", use_llm=True).json()
    assert r["source"].startswith("offline rules")


def test_explain_uses_valid_model_reply_and_labels_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(
        "412 day old keys and 14 unsigned artifacts: switch to OIDC.", "fallback", "small CPU model"))
    r = post("/api/explain", change="release:harden", use_llm=True).json()
    assert r["text"].startswith("412 day") and r["source"] == "small CPU model"


def test_explain_rejects_model_reply_with_new_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Saves $77,777 monthly.", "free", "free model"))
    r = post("/api/explain", change="release:harden", use_llm=True).json()
    assert "412 days" in r["text"] and "rejected" in r["source"]


@pytest.mark.parametrize("reply,kept", [("Pulls hit a rate limit; use a cache.", True),
                                        ("It failed 9999 times.", False)])
def test_diagnosis_explanation_validated(monkeypatch, reply, kept):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(reply, "fallback", "small CPU model"))
    r = post("/api/diagnose", sample="ds-03", use_llm=True).json()["explanation"]
    assert (r["text"] == reply) is kept


def test_busy_429_is_retried_then_limit_is_final(monkeypatch):
    import io
    import urllib.error

    calls = []

    def fake(req, timeout=0):
        calls.append(1)
        body = b'{"error":{"limit":"hourly"}}' if len(calls) == 2 else b'{"error":"busy"}'
        raise urllib.error.HTTPError("u", 429, "x", {"Retry-After": "0"}, io.BytesIO(body))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr("urllib.request.urlopen", fake)
    with pytest.raises(llm.LimitReached):
        llm.chat("s", "p")
    assert len(calls) == 2
