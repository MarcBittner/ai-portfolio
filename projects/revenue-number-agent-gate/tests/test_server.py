import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from revgate import agent
from revgate.main import MAX_BODY, create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "assets" / "a.js").write_text("1")
    agent.reset()
    return TestClient(create_app(tmp_path))


@pytest.fixture
def gateway(monkeypatch):
    """A real HTTP server in the place of the model."""
    seen, reply = [], {"status": 200, "content": ""}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            body = json.dumps({"choices": [{"message": {"content": reply["content"]}}]}).encode()
            self.send_response(reply["status"])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    yield seen, reply
    server.shutdown()


def order(client, **more):
    return {**client.get("/api/sample").json(), "reads": ["period", "currency"], **more}


def test_health_page_and_headers(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert client.get("/nowhere").status_code == 404
    assert set(client.get("/api/sql").json()) == {"bridge", "ledger"}


def test_health_before_the_page_is_built(tmp_path):
    c = TestClient(create_app(tmp_path / "none"))
    assert c.get("/health").status_code == 200 and c.get("/").status_code == 404


def test_rules_propose_and_code_refuses_what_is_not_proved(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/propose", json=order(client)).json()
    assert (r["source"], r["why"]) == ("rules", "No model is connected.")
    ok = {(w["id"], w["field"]) for w in r["writes"] if w["ok"]}
    # Six firms: seats at Tollgate and Fernway, seats and price at Union Dock, price at Lakeshore, two that ended
    assert ok == {("A102", "seats"), ("A113", "seats"), ("A130", "seats"), ("A130", "price"), ("A128", "price"),
                  ("A119", "status"), ("A119", "end_date"), ("A134", "status"), ("A134", "end_date")}
    refused = {w["id"]: w["reason"] for w in r["writes"] if not w["ok"]}
    assert next(w["firm"] for w in r["writes"] if w["system"] == "ledger") == "Greywater Legal"
    assert "Two CRM accounts" in refused["A145"] and any("ledger decides" in x for x in refused.values())
    after = client.post("/api/decide", json=order(client, writes=[{k: w[k] for k in ("system", "id", "field", "value")}
                                                                 for w in r["writes"]])).json()
    # 35 and these six. The two that ended are now ended everywhere, so they leave the count.
    assert after["firms"] == {"all": 42, "agree": 39, "wrong": 3} and len(after["written"]) == 9


def test_with_our_own_reading_wrong_the_rules_would_damage_the_crm(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/propose", json=order(client, reads=[])).json()
    wrong = next(w for w in r["writes"] if w["id"] == "A109")
    assert wrong["value"] == "75.00" and not wrong["ok"] and "billing says 900" in wrong["reason"]


def test_the_model_never_sees_a_personal_field_and_is_judged_like_the_rules(client, gateway):
    seen, reply = gateway
    reply["content"] = 'Here: {"writes": [{"system": "crm", "id": "A102", "field": "seats", "value": 30, "why": "billing"},' \
                       '{"system": "crm", "id": "A113", "field": "seats", "value": "21", "why": "I am sure"}]}'
    r = client.post("/api/propose", json=order(client)).json()
    assert r["source"] == "model" and [w["ok"] for w in r["writes"]] == [True, False]
    path, headers, body = seen[0]
    assert path == "/v1/chat/completions" and headers["Authorization"] == "Bearer k"
    sent = json.dumps(body)
    assert "Tollgate Law" in sent and "contact_email" not in sent and "@" not in sent


@pytest.mark.parametrize("content", ["no", "{}", '{"writes": 5}', '{"writes": ["x"]}', '{"writes": []}'])
def test_an_unreadable_answer_falls_back_to_rules(client, gateway, content):
    gateway[1]["content"] = content
    r = client.post("/api/propose", json=order(client)).json()
    assert r["source"] == "rules" and "model" in r["why"]


def test_dead_model_and_hourly_limit(client, gateway, monkeypatch):
    gateway[1]["status"] = 500
    assert client.post("/api/propose", json=order(client)).json()["why"] == "The model did not answer."
    monkeypatch.setattr(agent, "MAX_CALLS_PER_HOUR", 1)
    assert "this hour" in client.post("/api/propose", json=order(client)).json()["why"]


def test_wrong_input_is_refused_in_words(client):
    assert "account_id" in client.post("/api/decide", json=order(client, crm="a,b\n1,2")).json()["detail"]
    for body in ({}, [], {**order(client), "now": 5}, {**order(client), "crm": "x" * 300_001}):
        r = client.post("/api/decide", json=body)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert "limit is 300,000" in r.json()["detail"]
    assert client.post("/api/decide", content=b"x" * (MAX_BODY + 1)).status_code == 413


def test_two_visitors_at_once_do_not_mix(client):
    a, b = order(client), order(client, reads=[])
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda o: client.post("/api/decide", json=o).json()["firms"]["agree"], [a, b] * 12))
    assert got == [35, 24] * 12
