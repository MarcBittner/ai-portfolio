import pytest
from fastapi.testclient import TestClient

from agentsdk import api
from agentsdk.llm import Reply

c = TestClient(api.app)


def run(**kw):
    return c.post("/api/run", json={"session": "t-session", **kw}).json()


def test_health_and_index():
    assert c.get("/health").json() == {"ok": True}
    assert "Agent platform SDK" in c.get("/").text


def test_meta_lists_samples():
    m = c.get("/api/meta").json()
    assert len(m["samples"]["support"]) >= 5 and len(m["samples"]["clinical"]) == 12


def test_support_run_and_replay_is_idempotent():
    body = {"agent": "support", "customer": "C100", "text": "O-1001 pen leaked, refund £25"}
    s = "replay-1"
    for _ in range(2):
        r = c.post("/api/run", json={"session": s, **body}).json()
    assert r["state"]["refunds"] == [{"order_id": "O-1001", "amount": 2500, "reason": "damaged"}]
    assert r["state"]["audit_valid"]


def test_old_harness_double_refunds():
    body = {"agent": "support", "customer": "C100", "variant": "naive",
            "text": "O-1001 pen leaked, refund £25"}
    for _ in range(2):
        r = c.post("/api/run", json={"session": "replay-2", **body}).json()
    assert len(r["state"]["refunds"]) == 2


def test_clinical_run_signoff_roles():
    r = run(agent="clinical", patient="P-01", question="starter")
    rid = next(iter(r["state"]["recs"]))
    denied = c.post("/api/signoff", json={"session": "t-session", "rec_id": rid, "approve": True,
                                          "role": "decision_support"}).json()
    assert denied["result"]["status"] == "denied"
    ok = c.post("/api/signoff", json={"session": "t-session", "rec_id": rid, "approve": True}).json()
    assert ok["result"]["status"] == "ok"


def test_bad_inputs():
    assert c.post("/api/run", json={"session": "x", "agent": "support"}).status_code == 400
    assert c.post("/api/run", json={"session": "ok-session", "agent": "zzz"}).status_code == 400
    assert c.post("/api/evals", json={"variant": "bogus"}).status_code == 400
    assert c.post("/api/traces/T-999/promote", json={"session": "ok-session"}).status_code == 404


def test_evals_endpoint_and_promotion():
    s = "promo-1"
    assert c.post("/api/traces/T-102/promote", json={"session": s}).json()["extra_cases"] == 1
    r = c.post("/api/evals", json={"session": s}).json()
    assert r["gate"]["ok"] and r["classes"]["production_learning"]["total"] == 1
    assert not c.post("/api/evals", json={"variant": "naive"}).json()["gate"]["ok"]


def test_model_eval_needs_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.post("/api/evals", json={"use_model": True}).status_code == 503


def test_model_run_labels_tier(monkeypatch):
    monkeypatch.setattr(api, "gateway_completer",
                        lambda v="": (lambda s, p, n: Reply("refund_request", "fallback", "small")))
    r = run(agent="support", customer="C100", use_model=True,
            text="The needles in O-1002 arrived damaged, refund please")
    assert r["trace"]["tier"] == "fallback" and r["trace"]["model_calls"] >= 1


def test_tamper_breaks_chain():
    run(agent="support", customer="C100", text="Where is O-1001?")
    r = c.post("/api/audit/tamper", json={"session": "t-session"}).json()
    assert r["state"]["audit_valid"] is False


def test_router_endpoint():
    r = c.get("/api/router?calls=1000&down=open-weight-small").json()
    assert r["rows"][0]["picked"] == "mid-hosted"


@pytest.mark.parametrize("sid", ["a", "bad id!", "x" * 50])
def test_session_id_validated(sid):
    assert c.post("/api/run", json={"session": sid, "agent": "support", "text": "hi"}).status_code == 400
