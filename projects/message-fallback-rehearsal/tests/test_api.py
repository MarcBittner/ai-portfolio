import json
import threading
import time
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


def test_names_in_any_alphabet_are_masked_before_the_model_sees_them(model):
    model["reply"] = json.dumps(RIGHT)
    lines = [json.loads(x) for x in sample().splitlines()]
    for i, x in enumerate(lines):
        x["shop"]["name"] = f"Zoë Иванова {i}"
    client.post("/api/read-log", json={"text": "\n".join(map(json.dumps, lines))})
    seen = json.loads(json.loads(model["sent"])["messages"][1]["content"])
    assert next(c for c in seen if c["name"] == "shop.name")["shapes"][0] == "Aaa Aaaaaaa 9"


def test_a_request_that_is_far_too_large_is_refused_before_it_is_read():
    r = client.post("/api/read-log", content=b"x" * 7_000_001, headers={"content-type": "application/json"})
    assert r.status_code == 413 and "too large" in r.json()["detail"]
    r = client.post("/api/read-log", content=iter([b"x"]), headers={"content-type": "application/json"})
    assert r.status_code == 411


def test_large_logs_are_read_one_at_a_time(monkeypatch):
    monkeypatch.setattr(main, "LARGE", 10)
    now, most = [], []

    def slow(text):
        now.append(1)
        most.append(len(now))
        time.sleep(0.1)
        now.pop()
        raise main.logs.LogError("done")
    monkeypatch.setattr(main.logs, "rows", slow)
    with TestClient(main.app) as one_loop, ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda _: one_loop.post("/api/read-log", json={"text": "x" * 20}).status_code, range(4)))
    assert codes == [422] * 4 and max(most) == 1


def test_the_hourly_limit_for_model_calls(model, monkeypatch):
    monkeypatch.setattr(columns_model, "HOURLY_CALLS", 1)
    model["reply"] = json.dumps(RIGHT)
    text = sample()
    assert [client.post("/api/read-log", json={"text": text}).json()["by"] for _ in range(3)] == ["model", "rules", "rules"] and model["calls"] == 1


def test_a_dead_model_address(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert client.post("/api/read-log", json={"text": sample()}).json()["by"] == "rules"


def test_the_reader_can_choose_the_columns(model):
    r = client.post("/api/read-log", json={"text": sample(), "columns": {**RIGHT, "statuses": {**RIGHT["statuses"], "UNDELIV": ""}}}).json()
    assert r["by"] == "you" and "UNDELIV" in r["problems"][0] and r["report"] is None and model["calls"] == 0
    r = client.post("/api/read-log", json={"text": sample(), "columns": {"time": ["x"], "statuses": 3}})
    assert r.status_code == 200 and r.json()["problems"]
    assert client.post("/api/read-log", json={"text": "hello"}).status_code == 422
