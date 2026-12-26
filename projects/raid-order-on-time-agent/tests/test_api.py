import copy
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from raidontime import model
from raidontime.main import app
from raidontime.prompt import LIVE

GOOD = (LIVE.replace("runs_in_history", "runs_that_count")
        + "\nExpected finish: {{finish_estimate}}\nState of the game data: {{pull_state}}")


@pytest.fixture(autouse=True)
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    model.cache.clear()
    model.calls.clear()
    model.resting_until = 0.0
    with TestClient(app) as c:
        yield c


def replay(client, template=LIVE, **more):
    r = client.post("/api/replay", json={"template": template, **more})
    assert r.status_code == 200, r.text
    return {x["id"]: x for x in r.json()["results"]}


def wrong(results):
    return [i for i, r in results.items() if r["problems"]]


def test_live_prompt_and_fixed_prompt(client):
    assert len(wrong(replay(client))) == 7
    assert wrong(replay(client, GOOD)) == []


def test_publish_is_refused_until_every_reply_is_right(client):
    r = client.post("/api/publish", json={"template": LIVE, "only": ["A-1029"]})
    assert r.status_code == 409 and len(r.json()["wrong"]) == 7
    assert client.post("/api/publish", json={"template": GOOD}).status_code == 200


def test_private_history_stays_private_until_the_customer_opens_it(client):
    again = replay(client, GOOD, only=["A-1051"], changes={"A-1051": {"pulled_again": True}})["A-1051"]
    assert again["status"] == "cannot_confirm" and "privacy settings" in again["reply"]
    assert again["facts"]["pull"]["tried_at"] == "2026-12-20T18:00:00Z"
    opened = replay(client, GOOD, only=["A-1051"], changes={"A-1051": {"opened": True}})["A-1051"]
    assert opened["status"] == "on_time" and "3 of 4" in opened["reply"] and not opened["problems"]


def test_one_visitors_change_does_not_reach_another(client):
    replay(client, changes={"A-1051": {"opened": True}, "A-1042": {"target": 9}})
    after = replay(client)
    assert after["A-1051"]["facts"]["count"] == 1 and after["A-1042"]["facts"]["target"] == 3


def test_own_pull_is_judged(client):
    pull = copy.deepcopy(next(o for o in client.get("/api/sample").json()["orders"] if o["id"] == "A-1042")["pull"])
    last = pull["characters"]["2305843009400000101"]["Response"]["activities"][-1]
    last["values"]["completed"]["basic"]["value"] = 1
    r = replay(client, only=["A-1042"], changes={"A-1042": {"pull": pull}})["A-1042"]
    assert r["facts"]["status"] == "done"


@pytest.mark.parametrize("change,part", [
    ({"pull": {"hello": 1}}, "This is not an activity history reply"),
    ({"pull": [1]}, "must be a JSON object"),
    ({"target": 0}, "Runs bought"),
    ({"promised": "soon"}, "Promised by"),
    ({"promised": "2026-12-01T00:00:00Z"}, "later than Order placed"),
    ({"now": "9999-01-01T00:00:00Z"}, "2015 to 2039"),
    ({"sessions": [["2026-12-21T20:00:00Z", "2026-12-21T19:00:00Z"]]}, "end after it starts"),
])
def test_wrong_input_gets_a_plain_sentence(client, change, part):
    r = client.post("/api/replay", json={"template": LIVE, "changes": {"A-1042": change}})
    assert r.status_code == 422 and part in r.json()["error"]


def test_other_refusals(client):
    assert client.post("/api/replay", json={"template": "{{nope}}"}).status_code == 422
    assert client.post("/api/replay", json={"template": LIVE, "only": ["X"]}).status_code == 422
    assert client.post("/api/replay", content=b"x" * 400_001).status_code == 413
    assert client.post("/api/replay", content=b"{").status_code == 422


@pytest.fixture
def gateway(monkeypatch):
    """A real HTTP server that answers like a model gateway with whatever `box` holds."""
    box = {"content": "", "code": 200, "seen": []}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            box["seen"].append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
            body = json.dumps({"choices": [{"message": {"content": box["content"]}}]}).encode()
            self.send_response(box["code"])
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), H)
    Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    yield box
    server.shutdown()


def test_model_reply_is_used_and_checked(client, gateway):
    gateway["content"] = '```json\n{"status": "on_time", "reply": "You are at 3 of 3, last one Mon 21 Dec 21:30 UTC."}\n```'
    r = replay(client, GOOD, only=["A-1042"])["A-1042"]
    assert r["writer"] == "model" and r["problems"] == ["It says 3 of 3. The pull supports 2 of 3."]
    assert gateway["seen"][0][0] == "/v1/chat/completions"
    replay(client, GOOD, only=["A-1042"])
    assert len(gateway["seen"]) == 1


@pytest.mark.parametrize("content,code", [("I think it is fine", 200), ('{"status": "ok", "reply": "x"}', 200),
                                          (None, 200), ("", 500)])
def test_model_that_fails_is_replaced_and_named(client, gateway, content, code):
    gateway.update(content=content, code=code)
    r = replay(client, GOOD, only=["A-1042"])["A-1042"]
    assert r["writer"] == "rules" and "model did not answer" in r["why_rules"] and not r["problems"]


def test_dead_address_is_tried_once_and_then_left_alone(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert all(r["writer"] == "rules" for r in replay(client, GOOD).values())
    assert len(model.calls) <= model.AT_ONCE


def test_model_calls_have_a_limit(client, gateway, monkeypatch):
    gateway["content"] = '{"status": "done", "reply": "Done."}'
    monkeypatch.setattr(model, "PER_MINUTE", 3)
    results = replay(client, GOOD).values()
    assert sum(r["writer"] == "model" for r in results) == 3


def test_text_that_is_not_valid_unicode_does_not_break_the_server(client):
    r = client.post("/api/replay", content=b'{"template": "\\ud800 {{order_title}}"}',
                    headers={"content-type": "application/json"})
    assert r.status_code == 200 and "\\ud800" in r.text


def test_not_a_number_in_a_pull_is_refused(client):
    r = client.post("/api/replay", headers={"content-type": "application/json"},
                    content=b'{"template": "a", "changes": {"A-1042": {"pull": {"a": NaN}}}}')
    assert r.status_code == 422
