import pytest
from fastapi.testclient import TestClient

from kyb_desk import llm, memo
from kyb_desk.api import app
from kyb_desk.workspace import DEMO_KEY

H = {"Authorization": f"Bearer {DEMO_KEY}"}


@pytest.fixture()
def c():
    with TestClient(app) as cl:
        cl.get("/api/v1/bootstrap")
        yield cl


def test_no_session_is_refused():
    with TestClient(app) as cl:
        assert cl.get("/api/v1/cases").status_code == 401
        assert cl.get("/api/v1/cases", headers={"Authorization": "Bearer nope"}).status_code == 401
        assert cl.get("/api/v1/cases", headers=H).status_code == 200


def test_post_case_runs_the_workflow_and_is_idempotent(c):
    body = c.get("/api/v1/samples/case").json()
    r1 = c.post("/api/v1/cases", json=body, headers={"Idempotency-Key": "abc"})
    assert r1.status_code == 201 and r1.json()["outcome"] == "cleared" and r1.json()["webhook"]["status"] == "delivered"
    r2 = c.post("/api/v1/cases", json=body, headers={"Idempotency-Key": "abc"})
    assert r2.headers["idempotent-replay"] == "true" and r2.json()["id"] == r1.json()["id"]
    assert len(c.get("/api/v1/cases").json()) == 7
    body["name"] = "Other Name LLC"
    assert c.post("/api/v1/cases", json=body, headers={"Idempotency-Key": "abc"}).status_code == 422


def test_unknown_business_is_rejected_not_found_in_registry(c):
    body = c.get("/api/v1/samples/case").json()
    body["name"] = "Nowhere Widgets Inc"
    r = c.post("/api/v1/cases", json=body).json()
    assert r["outcome"] == "reject" and any("registry" in x for x in r["reasons"])


def test_decision_fires_a_signed_webhook_with_retries(c):
    c.post("/api/v1/webhooks/sink", json={"mode": "flaky"})
    d = c.post("/api/v1/cases/bluewater-marine/decision", json={"outcome": "cleared", "reason": "collateral covers the gap"}).json()
    assert d["summary"]["human"]["outcome"] == "cleared" and d["summary"]["outcome"] == "refer"
    hooks = c.get("/api/v1/webhooks").json()["deliveries"]
    assert hooks[0]["status"] == "delivered" and [a["code"] for a in hooks[0]["attempts"]] == [503, 503, 200]
    assert c.post("/api/v1/webhooks/test", json={"tamper": True}).json()["status"] == "rejected"


def test_replay_reports_decision_changes(c):
    c.put("/api/v1/workflow", json={"tenant": "fintech"})
    r = c.post("/api/v1/workflow/replay").json()
    changed = {x["id"]: (x["before"], x["after"]) for x in r["changes"] if x["changed"]}
    assert changed["bluewater-marine"] == ("refer", "cleared")


def test_metrics_and_eval(c):
    m = c.get("/api/v1/metrics").json()
    assert {s["step"] for s in m["steps"]} >= {"entity", "screening", "spreading"}
    assert c.post("/api/v1/eval/run").json()["gate"]["pass"]


def test_memo_grounding_rejects_an_invented_number(c, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(memo.llm, "chat", lambda *a, **k: ("Revenue was $9,999,999 [F1].", {"ms": 5, "tier": "t", "label": "l", "tokens_in": 10, "tokens_out": 5}))
    d = c.post("/api/v1/cases/harbor-pine/memo", json={"use_model": True}).json()
    assert d["memo"]["source"] == "template" and "rejected" in d["memo"]["note"]
    row = c.get("/api/v1/metrics").json()["model_calls"][0]
    assert row["calls"] == 1 and row["accepted"] == 0


def test_memo_accepts_a_grounded_draft(c, monkeypatch):
    fs = c.get("/api/v1/cases/harbor-pine").json()["facts"]
    ok_text = f"The business is {fs[0]['display']} [{fs[0]['id']}]."
    monkeypatch.setattr(memo.llm, "chat", lambda *a, **k: (ok_text, {"ms": 5, "tier": "t", "label": "l", "tokens_in": 10, "tokens_out": 5}))
    d = c.post("/api/v1/cases/harbor-pine/memo", json={"use_model": True}).json()
    assert d["memo"]["source"] == "model"


def test_model_absence_is_reported_not_hidden(c, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = c.post("/api/v1/cases/harbor-pine/memo", json={"use_model": True}).json()
    assert "no model draft" in d["memo"]["note"]
    assert llm.configured() is False
    s = c.post("/api/v1/cases/bluewater-marine/suggest", json={"use_model": True}).json()
    assert s["items"][0]["suggestion"]["source"] == "rules" and s["items"][0]["suggestion"]["account"] == "long_term_debt"


def test_memo_grounding_rejects_a_judgment_and_an_uncited_sentence(c, monkeypatch):
    fs = c.get("/api/v1/cases/harbor-pine").json()["facts"]
    cite = f"[{fs[0]['id']}]"
    for text, why in [(f"The business is robust {cite}.", "judgment"), (f"The business is {fs[0]['display']} {cite}. It is old.", "cite no fact"), (f"Coverage is within the policy limit {cite}.", "judgment")]:
        monkeypatch.setattr(memo.llm, "chat", lambda *a, _t=text, **k: (_t, {"ms": 5, "tier": "t", "label": "l", "tokens_in": 10, "tokens_out": 5}))
        d = c.post("/api/v1/cases/harbor-pine/memo", json={"use_model": True}).json()
        assert d["memo"]["source"] == "template" and why in d["memo"]["note"]
