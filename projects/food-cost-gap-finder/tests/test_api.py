import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from gapfinder import main, notes

client = TestClient(main.app)
BODY = {"notes": [{"note": "N3", "store": "Elm Ave", "text": "Sent 2 cases of wings over to Mill Rd."}],
        "items": [{"item": "Chicken wings", "unit": "lb", "other_names": "wings"}], "stores": ["Elm Ave", "Mill Rd"]}
RIGHT = {"note": "N3", "kind": "transfer", "item": "Chicken wings", "qty": 2, "unit": "case", "from_store": "Elm Ave", "to_store": "Mill Rd",
         "quote": "Sent 2 cases of wings over to Mill Rd"}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    notes.forget()


@pytest.fixture
def model(monkeypatch):
    """A real HTTP server in place of the model. `reply` is the text it answers with."""
    state = {"reply": "", "calls": 0, "status": 200}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            state["calls"] += 1
            state["path"] = self.path
            state["sent"] = json.loads(self.rfile.read(int(self.headers["content-length"])))
            self.send_response(state["status"])
            self.end_headers()
            self.wfile.write(json.dumps({"model": "test-model", "choices": [{"message": {"content": state["reply"]}}]}).encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    yield state
    srv.shutdown()


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_without_a_model_the_rules_read_the_notes_and_say_so():
    r = client.post("/api/read-notes", json=BODY).json()
    assert r["reader"] == "rules" and "No model" in r["reason"]
    assert [c["to_store"] for c in r["claims"]] == ["Mill Rd"]


def test_a_model_answer_is_checked_claim_by_claim(model):
    model["reply"] = "```json\n" + json.dumps({"claims": [RIGHT, {**RIGHT, "qty": 4}]}) + "\n```"
    r = client.post("/api/read-notes", json=BODY).json()
    assert (r["reader"], r["label"], len(r["claims"]), len(r["refused"])) == ("model", "test-model", 1, 1)
    assert "number" in r["refused"][0]["why"]
    assert model["path"] == "/v1/chat/completions"
    client.post("/api/read-notes", json=BODY)
    assert model["calls"] == 1


@pytest.mark.parametrize("reply, status", [("I think they sent some wings.", 200), ("{}", 500), ('{"claims": "none"}', 200), ('{"claims": [7]}', 200)])
def test_a_broken_model_falls_back_to_the_rules(model, reply, status):
    model.update(reply=reply, status=status)
    r = client.post("/api/read-notes", json=BODY)
    assert r.status_code == 200 and r.json()["reader"] == "rules" and len(r.json()["claims"]) == 1


def test_a_dead_address_falls_back_and_recovers(monkeypatch, model):
    alive = model and __import__("os").environ["LLM_GATEWAY_URL"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert client.post("/api/read-notes", json=BODY).json()["reader"] == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", alive)
    model["reply"] = json.dumps({"claims": [RIGHT]})
    assert client.post("/api/read-notes", json=BODY).json()["reader"] == "model"


def test_the_hourly_limit_keeps_the_app_usable(monkeypatch, model):
    monkeypatch.setattr(notes, "HOURLY_CALLS", 0)
    r = client.post("/api/read-notes", json=BODY).json()
    assert r["reader"] == "rules" and "limit" in r["reason"] and model["calls"] == 0


def test_too_much_is_refused_in_plain_words():
    r = client.post("/api/read-notes", json={**BODY, "notes": BODY["notes"] * 201})
    assert r.status_code == 422 and "200 notes" in r.json()["detail"]
    r = client.post("/api/read-notes", json={"notes": 3})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    long = {**BODY, "notes": [{**BODY["notes"][0], "text": "x" * 1001}]}
    assert client.post("/api/read-notes", json=long).json()["detail"] == "Note 1: the text is longer than 1000 characters."


def test_a_huge_request_is_refused_before_it_is_read():
    r = client.post("/api/read-notes", content=b"x" * 2_000_001)
    assert r.status_code == 413 and "too large" in r.json()["detail"]


def test_a_wrong_address_shows_a_page_with_a_way_back():
    r = client.get("/no-such-page")
    assert r.status_code == 404 and 'href="/"' in r.text
