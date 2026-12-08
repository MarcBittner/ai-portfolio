import logging

import pytest
from fastapi.testclient import TestClient

from investing_explainer import api, db, deps, evaluate, explain, guard, ledger, llm

ANA = {"Authorization": "Bearer demo-ana"}
BEN = {"Authorization": "Bearer demo-ben"}


@pytest.fixture()
def conn():
    c = db.connect()
    db.init(c)
    return c


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.create_app())


def test_figures_reproduce(conn):
    a = ledger.month_figures(conn, 1, "2026-11")
    b = ledger.month_figures(conn, 1, "2026-11")
    assert a == b
    assert a["deposited_cents"] == 25000
    assert a["invested_cents"] == 20000 + 4000 + 500 * 11
    assert a["buy_count"] == 2
    assert a["fees_cents"] == 310 + 12 * 11


def test_stale_connection_detected_only_for_ana(conn):
    stale = [c for c in ledger.connections(conn, 1) if c["stale"]]
    assert [c["institution"] for c in stale] == ["Lakeside Credit Union"]
    assert "healthy" in stale[0]["diagnosis"]
    assert not any(c["stale"] for c in ledger.connections(conn, 2))
    assert ledger.month_figures(conn, 1, "2026-11")["stale_connections"] == 1


def test_december_boundary():
    assert ledger.month_bounds("2026-12") == ("2026-12-01", "2027-01-01")


def test_index_changes_plan(conn):
    p = ledger.explain_plans(conn)
    assert any("SCAN" in d for d in p["without_index"])
    assert any("idx_txn_user_date" in d for d in p["with_index"])


@pytest.mark.parametrize("q", ["Should I buy more?", "Is now a good time to sell?",
                               "Will the market go up?"])
def test_advice_refused(q):
    assert guard.classify(q)[0] == "advice"


def test_answerable_and_out_of_scope():
    assert guard.classify("How much did I invest?") == ("answer", "invested_cents")
    assert guard.classify("tell me a joke")[0] == "out_of_scope"


def test_template_passes_validator(conn):
    f = ledger.month_figures(conn, 1, "2026-10")
    assert explain.validate(explain.template(f), f)[0]


def test_validator_rejects_invented_number_and_advice(conn):
    f = ledger.month_figures(conn, 1, "2026-10")
    assert not explain.validate("You deposited $999.00 and invested $1.00.", f)[0]
    ok = explain.template(f) + " You should buy more."
    assert explain.validate(ok, f) == (False, "advice language")


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_auth_required(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_cross_user_read_is_404_and_audited(client):
    ok = client.get("/api/users/1/transactions?month=2026-11", headers=ANA)
    assert ok.status_code == 200 and len(ok.json()) > 5
    bad = client.get("/api/users/2/transactions?month=2026-11", headers=ANA)
    assert bad.status_code == 404
    assert "user 2" in client.get("/api/audit", headers=ANA).json()[0]["detail"]
    assert client.get("/api/audit", headers=BEN).json() == []


def test_access_token_never_in_responses(client):
    body = client.get("/api/connections", headers=ANA).text
    assert "access-sandbox" not in body and "…7f31" in body


def test_redaction_in_logs(client, caplog):
    with caplog.at_level(logging.INFO, logger="investing"):
        client.get("/api/me", headers=ANA)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "demo-ana" not in text and "[redacted]" in text
    assert "[redacted]" in api.redact("token access-sandbox-ana-checking-7f31")


def test_explain_reject_restores_previous(client):
    first = client.post("/api/explain", json={"month": "2026-11", "narrator": "template"},
                        headers=ANA).json()
    second = client.post("/api/explain", json={"month": "2026-11", "narrator": "template"},
                         headers=ANA).json()
    r = client.post(f"/api/explanations/{second['id']}/reject", headers=ANA).json()
    assert r["restored"] == first["id"]
    rows = {e["id"]: e["status"] for e in
            client.get("/api/explanations?month=2026-11", headers=ANA).json()}
    assert rows == {first["id"]: "active", second["id"]: "rejected"}
    actions = [a["action"] for a in client.get("/api/audit", headers=ANA).json()]
    assert actions.count("explain") == 2 and "reject" in actions


def test_cannot_reject_another_users_explanation(client):
    e = client.post("/api/explain", json={"month": "2026-11", "narrator": "template"},
                    headers=ANA).json()
    assert client.post(f"/api/explanations/{e['id']}/reject", headers=BEN).status_code == 404


def test_model_output_rejected_falls_back_to_template(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": "You invested $12345.00 and deposited $1.00.", "tier": "fallback",
        "label": "small model"})
    r = client.post("/api/explain", json={"month": "2026-11", "narrator": "model"},
                    headers=ANA).json()
    assert r["source"] == "template" and "rejected" in r["label"]


def test_model_output_accepted_when_grounded(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    f = ledger.month_figures(_conn_for(client), 1, "2026-11")
    good = explain.template(f)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": good, "tier": "fallback", "label": "small model"})
    r = client.post("/api/explain", json={"month": "2026-11", "narrator": "model"},
                    headers=ANA).json()
    assert r["source"] == "model" and "fallback" in r["label"]


def test_gateway_down_labels_honestly(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    r = client.post("/api/explain", json={"month": "2026-11", "narrator": "model"},
                    headers=ANA).json()
    assert r["source"] == "template" and "unavailable" in r["label"]


def test_ask_flow(client):
    adv = client.post("/api/ask", json={"question": "Should I buy more?", "month": "2026-11"},
                      headers=ANA).json()
    assert adv["verdict"] == "advice"
    ans = client.post("/api/ask", json={"question": "What fees was I charged?",
                                        "month": "2026-11"}, headers=ANA).json()
    assert ans["answer"] == "In November 2026: $4.42 paid in fees."


def test_deps_status_logic():
    out = {d["package"]: d["state"] for d in deps.status({"fastapi": "0.100.0", "uvicorn": "0.34.0"})}
    assert out["fastapi"] == "needs patch" and out["uvicorn"] == "patched"
    assert out["legacy-bank-sdk"] == "not installed"


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def _conn_for(client):
    c = db.connect()
    db.init(c)
    return c


def test_gateway_429_retry_then_labelled(monkeypatch):
    import io
    import urllib.error

    calls = []

    def fake(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(
            "u", 429, "busy", {"Retry-After": "0"}, io.BytesIO(b'{"error":{"limit":"busy"}}')
        )

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", fake)
    with pytest.raises(llm.GatewayError, match="busy"):
        llm.chat("s", "p")
    assert len(calls) == 3


def test_gateway_visitor_limit_no_retry(monkeypatch):
    import io
    import urllib.error

    calls = []

    def fake(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(b'{"error":{"limit":"hourly"}}'))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", fake)
    with pytest.raises(llm.GatewayError, match="allowance"):
        llm.chat("s", "p")
    assert len(calls) == 1


def test_tidy_drops_cut_sentence():
    assert explain.tidy("You put in $250.00. Then you spent $4") == "You put in $250.00."
    assert explain.tidy("Done.") == "Done."
