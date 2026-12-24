import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from rehearsal import columns_model, main

client = TestClient(main.app)
RIGHT = {"time": "evt.at", "order": "shop.order_no", "message": "msg.sid", "channel": "msg.via", "status": "evt.dlr",
         "statuses": {"ACCEPTD": "sent", "ENROUTE": "sent", "DELIVRD": "delivered", "UNDELIV": "failed"}}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    columns_model._calls.clear()


@pytest.fixture
def model(monkeypatch):
    """A real HTTP server in place of the model."""
    state = {"reply": "", "status": 200, "calls": 0}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            state["calls"] += 1
            state["sent"] = self.rfile.read(int(self.headers["content-length"])).decode()
            self.send_response(state["status"])
            self.end_headers()
            self.wfile.write(json.dumps({"model": "test-model", "choices": [{"message": {"content": state["reply"]}}]}).encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}/v1")
    yield state
    srv.shutdown()


def sample():
    return client.get("/api/sample-log").json()["text"]


def test_health_and_a_rehearsal():
    assert client.get("/health").status_code == 200
    r = client.post("/api/rehearse", json={}).json()
    assert not r["go"] and r["orders"] == 400
    ref = r["causes"][0]["refs"][0]
    assert {e["who"] for e in r["cases"][ref]["events"]} == {"you", "provider", "phone"}


def test_two_visitors_do_not_change_each_other():
    fixed = {"options": {"same_key": True, "cancel_first": True}}
    alone = [client.post("/api/rehearse", json=b).json() for b in ({}, fixed)]
    with ThreadPoolExecutor(8) as pool:
        together = list(pool.map(lambda i: client.post("/api/rehearse", json=[{}, fixed][i % 2]).json(), range(16)))
    assert all(r == alone[i % 2] for i, r in enumerate(together))


@pytest.mark.parametrize("body", [{"options": {"fallback_after": 0}}, {"faults": {"timeouts": 99}}, {"faults": {"per_second": "many"}}, {"targets": {"twice": -1}}])
def test_settings_out_of_range_are_refused_in_words(body):
    r = client.post("/api/rehearse", json=body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_the_sample_log_is_read_by_rules_without_a_model():
    r = client.post("/api/read-log", json={"text": sample()}).json()
    assert (r["by"], r["columns"], r["problems"]) == ("rules", RIGHT, [])
    assert "No model" in r["reason"] and r["report"]["count"]["twice"] > 0


def test_the_model_sees_no_order_number_and_its_choice_is_used_when_it_reads_every_row(model):
    model["reply"] = json.dumps(RIGHT)
    r = client.post("/api/read-log", json={"text": sample()}).json()
    assert (r["by"], r["label"]) == ("model", "test-model")
    assert "D-1000" not in model["sent"] and "R-0001" not in model["sent"] and "DELIVRD" in model["sent"]


@pytest.mark.parametrize("reply, status, reason", [
    (json.dumps({**RIGHT, "order": "msg.sid", "message": "shop.order_no"}), 200, "refused"),
    (json.dumps({**RIGHT, "statuses": {"DELIVRD": "delivered"}}), 200, "refused"),
    (json.dumps({**RIGHT, "time": "made.up"}), 200, "refused"),
    ("Sure! The columns look fine.", 200, "usable"), ("{}", 500, "usable"), ('{"statuses": 4}', 200, "usable")])
def test_a_wrong_or_broken_model_answer_is_replaced_by_the_rules(model, reply, status, reason):
    model.update(reply=reply, status=status)
    r = client.post("/api/read-log", json={"text": sample()}).json()
    assert (r["by"], r["columns"]) == ("rules", RIGHT) and reason in r["reason"]


def test_a_dead_model_address(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert client.post("/api/read-log", json={"text": sample()}).json()["by"] == "rules"


def test_the_reader_can_choose_the_columns(model):
    r = client.post("/api/read-log", json={"text": sample(), "columns": {**RIGHT, "statuses": {**RIGHT["statuses"], "UNDELIV": ""}}}).json()
    assert r["by"] == "you" and "UNDELIV" in r["problems"][0] and r["report"] is None and model["calls"] == 0
    r = client.post("/api/read-log", json={"text": sample(), "columns": {"time": ["x"], "statuses": 3}})
    assert r.status_code == 200 and r.json()["problems"]
    assert client.post("/api/read-log", json={"text": "hello"}).status_code == 422
