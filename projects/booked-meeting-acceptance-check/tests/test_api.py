import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from meetingcheck.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    for k in ("LLM_GATEWAY_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(k, raising=False)


@pytest.fixture
def model(monkeypatch):
    """A real HTTP server in the shape of a chat completions address."""
    state = {"content": "", "seen": []}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            state["seen"].append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            body = json.dumps({"model": "test-model", "choices": [{"message": {"content": state["content"]}}]}).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    yield state
    srv.shutdown()


def sample(id):
    return next(c for c in client.get("/api/sample").json()["calls"] if c["id"] == id)


def says(*findings):
    return json.dumps({"findings": [dict(zip(("kind", "turn", "quote"), f, strict=True)) for f in findings]})


ODD = """Rep: How is the order desk doing?
Buyer: My best clerk handed in her notice over it.
Rep: Ten hours a week gone, I bet. Who decides?
Buyer: That's my decision."""


def odd():
    return sample("harrow") | {"transcript": ODD}


def test_the_model_adds_what_the_rules_missed_and_nothing_else(model):
    before = client.post("/api/check", json={"call": odd()}).json()
    assert next(f for f in before["facts"] if f["key"] == "pain")["status"] == "missing"
    model["content"] = "```json\n" + says(
        ("pain", 2, "My best clerk handed in her notice over it."),
        ("pain", 3, "Ten hours a week gone"),
        ("timing", 2, "over it"),
        ("contract", 4, "locked in until May"),
        ("agreed", 4, "That's my decision."),
        ("mood", 2, "My best clerk"),
        ("pain", 99, "x y z")) + "\n```"
    r = client.post("/api/reread", json={"call": odd()}).json()
    assert (r["source"], r["label"], r["added"]) == ("AI", "test-model", 1)
    reasons = " | ".join(r["dropped"])
    for why in ("the rep said this", "no date can be read", "not in that line", "no clear yes", "not something", "no such line"):
        assert why in reasons
    after = client.post("/api/check", json={"call": odd() | {"ai": r["findings"]}}).json()
    pain = next(f for f in after["facts"] if f["key"] == "pain")
    assert (pain["status"], pain["by"]) == ("stated", "AI")
    assert "LLM" not in json.dumps(model["seen"])


def test_a_browser_cannot_send_its_own_findings_past_the_check():
    forged = odd() | {"ai": [{"kind": "pain", "turn": 3, "quote": "Ten hours a week gone"}]}
    r = client.post("/api/check", json={"call": forged}).json()
    assert next(f for f in r["facts"] if f["key"] == "pain")["status"] == "missing"
    assert "the rep said this" in r["dropped"][0]


@pytest.mark.parametrize("content", ["Sorry, no.", '{"findings": 3}', '{"findings": [{"kind": "pain"}]}', "{broken}", ""])
def test_a_useless_model_answer_leaves_the_rules(model, content):
    model["content"] = content
    r = client.post("/api/reread", json={"call": odd()})
    assert r.status_code == 200 and r.json()["source"] == "rules" and "did not give a usable answer" in r.json()["label"]


def test_no_model_and_a_dead_model(monkeypatch):
    assert "No model is connected" in client.post("/api/reread", json={"call": odd()}).json()["label"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert client.post("/api/reread", json={"call": odd()}).json()["source"] == "rules"


def test_names_instead_of_labels():
    call = sample("harrow") | {"transcript": "Anna: How are orders?\nTom: We lose four hours a day on them."}
    r = client.post("/api/check", json={"call": call})
    assert r.status_code == 422 and r.json()["speakers"] == ["Anna", "Tom"]
    r = client.post("/api/check", json={"call": call | {"rep_name": "Anna"}})
    assert r.status_code == 200 and r.json()["turns"][1]["who"] == "buyer"


@pytest.mark.parametrize("change", [{"transcript": ""}, {"transcript": "no speakers here"}, {"company": ""},
                                    {"employees": -4}, {"transcript": "Rep: hi\n" * 5000}, {"call_date": "soon"}])
def test_bad_input_gets_a_readable_answer(change):
    r = client.post("/api/check", json={"call": sample("harrow") | change})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_health():
    assert client.get("/health").status_code == 200


def test_a_far_date_and_a_full_week_get_plain_words():
    r = client.post("/api/check", json={"call": sample("harrow") | {"call_date": "9999-12-01"}})
    assert r.status_code == 422 and "call date" in r.json()["detail"]
    r = client.post("/api/week", json={"calls": [sample("harrow")] * 41})
    assert r.json()["detail"] == "This page checks up to 40 meetings at a time. Remove one first."


def test_reading_twice_does_not_add_the_same_finding_twice(model):
    model["content"] = says(("pain", 2, "My best clerk handed in her notice over it."))
    first = client.post("/api/reread", json={"call": odd()}).json()
    again = client.post("/api/reread", json={"call": odd() | {"ai": first["findings"]}}).json()
    assert (first["added"], again["added"], again["findings"]) == (1, 0, [])
