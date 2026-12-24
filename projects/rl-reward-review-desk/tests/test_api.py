import json
import socket
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from rewarddesk.main import app

client = TestClient(app)
RULED = {"run-02": "pass", "run-03": "pass"}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def work(index=0, **more):
    s = client.get("/api/samples").json()[index]
    return {"spec": s["spec"], "recorded": s["recorded"], "rulings": {}, **more}


def gateway(monkeypatch, reply, status=200):
    """A real HTTP server that answers like an OpenAI-compatible gateway."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            body = json.dumps({"model": "test-model", "choices": [{"message": {"content": reply}}]}).encode()
            self.send_response(status)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    return server


def fix(finding="strict:customer_told", rulings=RULED):
    r = client.post("/api/fix", json=work(finding=finding, rulings=rulings))
    assert r.status_code == 200, r.text
    return r.json()


def test_approval_is_refused_until_every_problem_is_solved():
    body = work(rulings=RULED)
    submitted = body["spec"]["checks"]
    r = client.post("/api/decide", json={**body, "action": "approve"})
    assert r.status_code == 409 and "Doing nothing is paid" in r.json()["detail"]
    while found := client.post("/api/review", json=body).json()["findings"]:
        body["spec"]["checks"] = client.post("/api/fix", json={**body, "finding": found[0]["id"]}).json()["checks"]
    r = client.post("/api/decide", json={**body, "action": "approve", "submitted": submitted}).json()
    assert "Solve rate: 4 of 9" in r["text"] and "+ - id: refunds_nothing_extra" in r["text"]
    again = client.post("/api/open", json={"yaml": r["yaml"]}).json()
    assert again["spec"] == body["spec"] and again["recorded"] == body["recorded"]


def test_listing_record_states_what_the_reference_really_earns():
    body = work(1)
    body["spec"]["pass_at"] = 0.7
    body["spec"]["checks"].append({"id": "extra", "kind": "goal", "weight": 0.25, "sql": "SELECT count(*) = 9 FROM audit"})
    text = client.post("/api/decide", json={**body, "action": "approve"}).json()["text"]
    assert "Reference solution earns 0.80, doing nothing earns 0.00" in text


@pytest.mark.parametrize("field,value,says", [
    ("id", "bad name!", "use 1 to 40 letters, digits, dots, dashes or underscores"),
    ("weight", 0, "must be greater than 0"),
    ("sql", "", "must not be empty"),
    ("surprise", 1, "is not a known field"),
])
def test_a_refused_field_is_explained_in_plain_words(field, value, says):
    body = work()
    body["spec"]["checks"][0][field] = value
    detail = client.post("/api/review", json=body).json()["detail"]
    assert detail.startswith(f"checks[1].{field}: ") and says in detail


def test_send_back_note_names_each_problem_and_the_void_run():
    text = client.post("/api/decide", json=work(rulings=RULED, action="send_back")).json()["text"]
    for part in ("3 things must be solved", "run-02 and run-03", "run-07 and run-08", "run-05 is not counted"):
        assert part in text


def test_rules_explain_the_change_they_refused():
    s = fix()
    assert s["source"] == "Written by rules" and s["model_note"] == "No model is connected."
    assert s["tried"][0]["what"] == "Remove customer_told" and "run-10" in s["tried"][0]["because"]


def test_model_change_is_used_when_the_stored_runs_accept_it(monkeypatch):
    sql = "SELECT count(*) = 1 AND min(body) LIKE '%39.00%' FROM messages WHERE order_id = 'R-1042'"
    gateway(monkeypatch, "```json\n" + json.dumps({"action": "replace", "id": "customer_told", "sql": sql, "why": "ok"}) + "\n```")
    s = fix()
    assert s["source"] == "Written by test-model" and s["edits"][0]["after"]["sql"] == sql


def test_model_change_that_pays_wrong_work_is_refused(monkeypatch):
    gateway(monkeypatch, json.dumps({"action": "remove", "id": "customer_told"}))
    s = fix()
    assert s["source"] == "Written by rules" and "run-10" in s["model_note"]


@pytest.mark.parametrize("reply,status", [
    ("I cannot help", 200), ("{}", 200), ("{broken", 200), (None, 200), ("x", 500),
    ('{"action": "replace", "id": "customer_told", "sql": "DROP TABLE refunds"}', 200),
    ('{"action": "add", "id": "bad id!", "sql": "SELECT 1"}', 200),
    ('{"action": "add", "id": "n", "weight": -1, "sql": "SELECT 1"}', 200),
])
def test_useless_model_answers_fall_back_to_rules(monkeypatch, reply, status):
    gateway(monkeypatch, reply, status)
    s = fix()
    assert s["source"] == "Written by rules" and s["checks"] and s["model_note"] != "No model is connected."


def test_model_that_is_gone_falls_back_to_rules(monkeypatch):
    with socket.socket() as free:  # some hosts drop connections to low closed ports instead of refusing them
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{port}")
    assert "unavailable" in fix()["model_note"]


def test_visitors_do_not_see_each_other():
    bodies = [work(rulings=RULED if i % 2 else {}) for i in range(8)]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda b: client.post("/api/review", json=b).json(), bodies))
    assert [g["findings"][0]["kind"] for g in got] == ["ruling", "strict"] * 4


def test_wrong_input_is_answered_with_a_reason():
    body = work()
    body["spec"]["checks"][0]["weight"] = -1
    r = client.post("/api/review", json=body)
    assert r.status_code == 422 and r.json()["detail"].startswith("checks[1].weight")
    body = work()
    body["spec"]["seed"] = "CREATE TABLE a (b"
    assert "seed:" in client.post("/api/review", json=body).json()["detail"]
    assert client.post("/api/open", json={"yaml": "x" * 700_000}).status_code == 413
    assert client.post("/api/fix", json=work(finding="nope")).status_code == 422
    assert client.post("/api/fix", json=work(finding="ruling:run-02")).status_code == 422


def test_a_submission_that_eats_memory_or_time_is_stopped():
    bomb = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) "
    body = work()
    body["spec"]["seed"] += "CREATE TABLE big (x TEXT); INSERT INTO big " + bomb + "SELECT printf('%1000d', i) FROM n;"
    assert client.post("/api/review", json=body).status_code == 422
    body = work()
    body["spec"]["checks"] = [{"id": f"c{i}", "kind": "goal", "weight": 1, "sql": bomb + "SELECT max(i) FROM n"}
                              for i in range(20)]
    r = client.post("/api/review", json=body)
    assert r.status_code == 422 and "too long" in r.json()["detail"]
