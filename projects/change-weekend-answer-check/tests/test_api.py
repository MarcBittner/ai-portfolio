import copy
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from answercheck.main import app
from answercheck.samples import SAMPLES

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def model(monkeypatch):
    """A real OpenAI-shaped server on a local port; set `reply` to choose what it says."""
    state = {"reply": "", "status": 200, "asked": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["asked"].append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            body = json.dumps({"choices": [{"message": {"content": state["reply"]}}], "x_label": "test model"})
            self.send_response(state["status"])
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    yield state
    server.shutdown()


def case(sample=0, answer=0, **more):
    s = copy.deepcopy(SAMPLES[sample])
    return {"scenario": s["scenario"], "answer": s["answers"][answer]["text"], **more}


def post(path, body, status=200):
    r = client.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def test_reject_correct_recheck():
    body = case()
    assert post("/api/check", body)["verdict"] == "Reject"
    fixed = post("/api/correct", body)
    assert [e["change"] for e in fixed["edits"]] == ["CHG-1", "CHG-4", "CHG-5", "CHG-7"]
    assert post("/api/check", {**body, "answer": fixed["text"]})["verdict"] == "Accept"


def test_the_correction_lists_wrong_statements_too():
    fixed = post("/api/correct", case())
    assert fixed["stated"] == ["CHG-4: It says backing out takes 60 minutes. The brief says 120."]
    only_words = {**case(), "answer": SAMPLES[0]["answers"][1]["text"].replace("backout 45 min", "backout 5 min")}
    fixed = post("/api/correct", only_words)
    assert fixed["edits"] == [] and len(fixed["stated"]) == 1


def test_waking_the_dead_rule_turns_the_accepted_answer_into_a_reject():
    plain = case(answer=1)
    assert post("/api/check", plain)["verdict"] == "Accept"
    fix = next(t for t in post("/api/test-brief", plain)["traps"] if t["rule"] == "deadline")["fix"]
    plain["scenario"]["changes"][fix["path"][1]][fix["path"][2]] = fix["to"]
    again = post("/api/check", plain)
    assert again["verdict"] == "Reject" and [f["rule"] for f in again["findings"]] == ["deadline"]
    assert post("/api/check", {**plain, "answer": post("/api/correct", plain)["text"]})["verdict"] == "Accept"


def test_broken_brief_is_reported_and_repaired():
    body = case(sample=1)
    assert post("/api/check", body)["verdict"] == "Brief broken"
    assert "No valid plan" in post("/api/correct", body, 409)["detail"]
    fix = post("/api/test-brief", body)["conflict"]["fixes"][0]
    body["scenario"]["changes"][fix["path"][1]][fix["path"][2]] = fix["to"]
    assert post("/api/check", body)["verdict"] != "Brief broken"


def test_brief_survives_the_trip_through_yaml():
    s = case()["scenario"]
    text = post("/api/brief/text", {"scenario": s})
    assert "deadline" in text["text"]
    assert post("/api/brief/from-yaml", {"yaml": text["yaml"]})["scenario"] == s


@pytest.mark.parametrize("yaml, says", [
    ("", "mapping"), ("a: [", "line"), ("just words", "mapping"),
    ("a: &x [1]\nb: *x", "aliases"),
    ("title: t\nfirst_day: Sat\nwindows: [{opens: Sat 20:00, closes: Sat 19:00}]\n"
     "people: [{name: P, on: Sat 1:00, off: Sat 23:00}]\n"
     "changes: [{id: C-1, title: job, minutes: 5, backout: 1, can_do: [P]}]", "ends before it starts"),
    ("title: t\nfirst_day: Sat\nwindows: [{opens: Sat 20:00, closes: Sat 21:00}]\n"
     "people: [{name: P, on: Sat 1:00, off: Sat 23:00}]\n"
     "changes: [{id: C-1, title: job, minutes: 5, backout: 1, can_do: [Q]}]", "Q, who is not"),
    ("title: t\nfirst_day: Sat\nwindows: [{opens: 20 o'clock, closes: Sat 21:00}]\npeople: 7\nchanges: x",
     "day and time"),
])
def test_bad_yaml_gets_a_sentence(yaml, says):
    assert says in post("/api/brief/from-yaml", {"yaml": yaml}, 422)["detail"]


def test_circular_dependency_and_oversize_are_refused():
    body = case()
    body["scenario"]["changes"][3]["after"] = ["CHG-5"]
    assert "wait for each other" in post("/api/check", body, 422)["detail"]
    post("/api/check", {**case(), "answer": "x" * 13_000}, 422)
    post("/api/check", {**case(), "answer": "x" * 130_000}, 413)


def test_without_a_model_the_new_answer_is_rule_based_says_so_and_fails_on_backout():
    got = post("/api/new-answer", case())
    assert got["by_model"] is False and "rule-based" in got["source"]
    g = post("/api/check", {**case(), "answer": got["text"]})
    assert {f["rule"] for f in g["findings"]} == {"backout"}


def test_model_answer_is_used_and_labelled(model):
    model["reply"] = SAMPLES[0]["answers"][1]["text"]
    got = post("/api/new-answer", case())
    assert got["by_model"] and got["source"] == "test model"
    assert "Finance posts" in model["asked"][0]["messages"][1]["content"]


@pytest.mark.parametrize("reply, status", [("I am sorry, I cannot.", 200), ("", 200), ("x", 500)])
def test_useless_model_falls_back(model, reply, status):
    model.update(reply=reply, status=status)
    assert post("/api/new-answer", case())["by_model"] is False


def test_a_gateway_that_does_not_speak_http_falls_back(monkeypatch):
    with socket.create_server(("127.0.0.1", 0)) as s:
        def talk():
            for _ in range(2):
                c, _ = s.accept()
                if c.recv(65536):
                    c.sendall(b"nonsense\r\n\r\n")
                c.close()
        threading.Thread(target=talk, daemon=True).start()
        monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{s.getsockname()[1]}")
        monkeypatch.setenv("no_proxy", "127.0.0.1")
        assert post("/api/new-answer", case())["by_model"] is False


@pytest.mark.parametrize("url", ["http://127.0.0.1:1", "not an address", "http://bad host/", "http://[::1"])
def test_a_dead_or_wrong_address_falls_back(monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    assert post("/api/new-answer", case())["by_model"] is False


def test_a_body_without_a_length_is_refused():
    r = client.post("/api/check", content=(x for x in [b"{}"]))
    assert r.status_code == 411


VAGUE = ("We begin with the edge box: the network engineer patches it Saturday at 22:00.\n\n"
         + SAMPLES[0]["answers"][1]["text"].replace("CHG-1 Sat 22:00, Network lead, backout 30 min\n", ""))


def test_model_can_only_point_at_words_that_are_there(model):
    body = {**case(), "answer": VAGUE}
    assert post("/api/check", body)["unread"] == ["CHG-1"]
    model["reply"] = json.dumps([
        {"change": "CHG-1", "quote": "the network engineer patches it Saturday at 23:30"}])
    got = post("/api/read-rest", body)
    assert got["quotes"] == [] and "refused" in got["note"]
    model["reply"] = "```json\n" + json.dumps([
        {"change": "CHG-1", "quote": "the network engineer patches it Saturday at 22:00"}]) + "\n```"
    got = post("/api/read-rest", body)
    g = post("/api/check", {**body, "quotes": got["quotes"]})
    step = g["steps"][0]
    assert (step["start_text"], step["owner"], step["by_model"], step["line"]) == ("Sat 22:00", "Network lead", True, 0)
    assert g["verdict"] == "Accept" and g["unread"] == []


def test_no_model_leaves_it_unread_and_says_what_to_type():
    got = post("/api/read-rest", {**case(), "answer": VAGUE})
    assert got["quotes"] == [] and "CHG-1 Sat 20:00, Network lead" in got["note"]


def test_a_forged_quote_is_ignored():
    forged = [{"change": "CHG-1", "quote": "CHG-1 Sat 22:00, Network lead"}]
    assert post("/api/check", {**case(), "answer": VAGUE, "quotes": forged})["unread"] == ["CHG-1"]


def test_sheet_holds_verdict_solution_and_the_reviewers_reason():
    body = case()
    key = next(f["key"] for f in post("/api/check", body)["findings"] if f["rule"] == "approver")
    text = post("/api/sheet", {**body, "disputes": {key: "Emergency approval was signed twice"}})["markdown"]
    assert "**Verdict: Reject.**" in text and "Emergency approval was signed" in text
    assert "Reference solution" in text and "go/no-go by" in text and "> # Change weekend plan" in text


def test_health():
    assert client.get("/health").json() == {"status": "ok", "model": "none"}


def test_a_wrong_number_is_explained_in_words():
    body = case()
    body["scenario"]["changes"][0]["minutes"] = 0
    assert post("/api/check", body, 422)["detail"] == "changes 1, minutes: this should be greater than 0"
