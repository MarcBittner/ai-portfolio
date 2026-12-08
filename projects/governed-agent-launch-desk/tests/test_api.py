import pytest

from gw import make_gateway


def h(sid):
    return {"x-session": sid}


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Governed agent" in client.get("/").text


def test_month_queue_decide_audit_review(client):
    s = h("a")
    run = client.post("/api/run", headers=s).json()
    assert run == {"ran": 25, "queued": 12, "auto": 13}
    q = client.get("/api/queue", headers=s).json()
    assert len(q) == 12
    d = client.post("/api/decide", json={"ticket": q[0]["ticket"], "approve": True}, headers=s)
    assert d.json()["simulated"] is True
    assert client.post("/api/decide", json={"ticket": q[0]["ticket"], "approve": True},
                       headers=s).status_code == 409
    assert client.get("/api/audit", headers=s).json()["verify"]["ok"]
    client.post("/api/audit/tamper", headers=s)
    v = client.get("/api/audit", headers=s).json()["verify"]
    assert v["ok"] is False
    r = client.get("/api/review", headers=s).json()
    assert r["results"]["costly_errors"] == 0 and r["results"]["pending"] == 11
    assert len(r["runbook"]) == 6


def test_sessions_are_isolated(client):
    client.post("/api/run", headers=h("x"))
    assert client.get("/api/audit", headers=h("y")).json()["total"] == 0


def test_config_validation_and_eval(client):
    assert client.post("/api/config", json={"classify": "gpt"}, headers=h("c")).status_code == 422
    client.post("/api/config", json={"classify": "keyword", "bank_tripwire": False}, headers=h("c"))
    assert client.post("/api/eval", headers=h("c")).json()["decision"] == "BLOCKED"


def test_tamper_needs_a_run(client):
    assert client.post("/api/audit/tamper", headers=h("empty")).status_code == 409


@pytest.fixture
def gw(monkeypatch):
    def start(reply):
        srv = make_gateway(reply)
        monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_address[1]}")
        return srv
    return start


def test_gateway_classifier_label_and_tier(client, gw):
    gw("bank_detail_update")
    client.post("/api/config", json={"classify": "gateway"}, headers=h("g"))
    r = client.post("/api/ticket", json={"id": "T16"}, headers=h("g")).json()
    assert r["intent"] == "bank_detail_update"
    assert "fallback" in r["classifier"]["note"] and "small CPU model" in r["classifier"]["note"]


def test_gateway_garbage_becomes_unclear_and_queues(client, gw):
    gw("I think it is about bananas")
    client.post("/api/config", json={"classify": "gateway"}, headers=h("g2"))
    r = client.post("/api/ticket", json={"id": "T01"}, headers=h("g2")).json()
    assert r["intent"] == "unclear" and r["decision"]["action"] == "human"


def test_gateway_down_falls_back_to_rules_and_says_so(client):
    client.post("/api/config", json={"classify": "gateway"}, headers=h("g3"))
    r = client.post("/api/ticket", json={"id": "T02"}, headers=h("g3")).json()
    assert r["classifier"]["provider"] == "rules" and "unavailable" in r["classifier"]["note"]


def test_model_reply_with_invented_number_is_rejected(client, gw):
    gw("Invoice INV-2102 was paid 2026-11-14 and you get a 15 percent bonus.")
    client.post("/api/config", json={"classify": "rules", "draft": "gateway"}, headers=h("g4"))
    r = client.post("/api/ticket", json={"id": "T02"}, headers=h("g4")).json()
    assert "rejected" in r["reply_source"] and "bonus" not in r["reply"]


def test_announcement_rejects_invented_figures(client, gw):
    gw("We cut cost by 73 percent.")
    p = client.post("/api/backwards", json={"use_model": True}).json()
    assert p["announcement"]["source"].startswith("template (a draft")
