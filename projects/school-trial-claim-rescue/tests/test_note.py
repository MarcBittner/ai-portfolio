import json
import threading
from http.client import BadStatusLine
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from claimrescue import main, note

FACTS = {
    "opening": "Week 14 of 32. 4 of 22 tool schools are out of the analysis. The chance is 52%; the plan was 81%.",
    "claims": [
        {"id": "main", "status": "limits", "text": "This stands with limits. Part of it may come from which schools stayed."},
        {"id": "learners", "status": "lost", "text": "We cannot keep this promise. Describe how English learners used the tool."},
        {"id": "version", "status": "stands", "text": "This stands. The result belongs to the named version: 95% of minutes."},
        {"id": "contrast", "status": "limits", "text": "This stands with limits. 21% of students already use a chatbot."},
    ],
    "plan": "What we propose, for $57,000 of $60,000: test students in 2 schools.",
}


def reply(**change):
    out = json.loads(json.dumps(FACTS))
    for key, value in change.items():
        if key in ("opening", "plan"):
            out[key] = value
        else:
            next(c for c in out["claims"] if c["id"] == key).update(value)
    return json.dumps(out)


def problem(text):
    return note.problem(text, note.Facts(**FACTS))


def test_a_faithful_rewording_passes():
    better = "We are in week 14 of 32. Of 22 tool schools, 4 are out. The chance is 52%, where the plan was 81%."
    assert problem(reply(opening=better)) == ""
    assert problem("```json\n" + reply() + "\n```") == ""


@pytest.mark.parametrize("bad, why", [
    ("not json", "not in the form"),
    ("[]", "not in the form"),
    (json.dumps({"opening": 3, "claims": None, "plan": ""}), "not in the form"),
    (reply(main={"status": "stands"}), "status"),
    (reply(main={"id": "learners"}), "claims"),
    (reply(opening=FACTS["opening"].replace("52%", "62%")), "62"),
    (reply(opening=FACTS["opening"].replace(" The chance is 52%; the plan was 81%.", "")), "left out"),
    (reply(contrast={"text": "This stands with limits. Students already use a chatbot."}), "left out"),
    (reply(main={"text": "This stands with limits. Twice as many schools stayed."}), "twice"),
    (reply(learners={"text": "English learners used the tool and did well."}), "cannot keep"),
    (reply(main={"text": "The tool raises scores."}), "limits"),
    (reply(version={"text": "This stands and proves that the named version works: 95% of minutes."}), "proves"),
    (reply(plan="What we propose, for $57,000 of $60,000: test students in 2 schools. " + "More words. " * 60), "long"),
])
def test_an_unfaithful_draft_is_named_and_refused(bad, why):
    assert why in problem(bad)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    note.calls.clear()
    return TestClient(main.app)


@pytest.fixture
def gateway(monkeypatch):
    state = {"content": reply(), "status": 200, "seen": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["seen"].append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            self.send_response(state["status"])
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": state["content"]}}]}).encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{server.server_port}"
    yield state
    server.shutdown()


def test_without_a_gateway_the_rules_answer(client):
    d = client.post("/api/note", json=FACTS).json()
    assert d["source"] == "rules" and "No model" in d["reason"]


def test_a_good_model_draft_is_used(client, gateway, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", gateway["url"])
    d = client.post("/api/note", json=FACTS).json()
    assert d["source"] == "model" and d["note"]["plan"] == FACTS["plan"]


@pytest.mark.parametrize("change, why", [
    ({"content": reply(main={"status": "stands"})}, "status"),
    ({"status": 500}, "did not answer"),
    ({"status": 429}, "did not answer"),
    ({"content": None}, "not in the form"),
    ({"content": [{"type": "text", "text": "Hello"}]}, "not in the form"),
    ({"content": 7}, "not in the form"),
])
def test_a_bad_or_failing_model_gives_the_rules(client, gateway, monkeypatch, change, why):
    monkeypatch.setenv("LLM_GATEWAY_URL", gateway["url"])
    gateway.update(change)
    r = client.post("/api/note", json=FACTS)
    assert r.status_code == 200
    assert r.json()["source"] == "rules" and why in r.json()["reason"]


@pytest.mark.parametrize("url", ["http://127.0.0.1:9", "nonsense", "http://a bad host"])
def test_a_dead_address_gives_the_rules(client, monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    d = client.post("/api/note", json=FACTS).json()
    assert d["source"] == "rules" and "did not answer" in d["reason"]


def test_model_calls_are_capped_each_hour(client, gateway, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", gateway["url"])
    monkeypatch.setattr(note, "HOURLY_CAP", 2)
    sources = [client.post("/api/note", json=FACTS).json()["source"] for _ in range(3)]
    assert sources == ["model", "model", "rules"] and len(gateway["seen"]) == 2


def test_facts_of_another_shape_are_refused(client):
    assert client.post("/api/note", json={**FACTS, "claims": FACTS["claims"][:3]}).status_code == 422
    assert client.post("/api/note", json={**FACTS, "opening": "x" * 5000}).status_code == 422
    assert client.post("/api/note", json={**FACTS, "plan": "x" * 50000}).status_code == 413


def test_a_gateway_that_does_not_speak_http_gives_the_rules(client, monkeypatch):
    def broken(*_, **__):
        raise BadStatusLine("garbage")

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(note.urllib.request, "urlopen", broken)
    d = client.post("/api/note", json=FACTS).json()
    assert d["source"] == "rules" and "did not answer" in d["reason"]


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_the_framework_pages_are_off(client, path):
    assert client.get(path).status_code == 404


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
