import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from recheck import model
from recheck.main import app

client = TestClient(app)
DAY = "2026-12-28"


@pytest.fixture
def gateway(monkeypatch):
    """A real local HTTP server that answers like an OpenAI-compatible gateway."""
    seen, reply = [], {"status": 200, "content": "[]"}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            body = reply.get("raw") or json.dumps({"choices": [{"message": {"content": reply["content"]}}]})
            self.send_response(reply["status"])
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    yield seen, reply
    server.shutdown()
    server.server_close()


def desk(**body):
    r = client.post("/api/desk", json={"as_of": DAY} | body)
    assert r.status_code == 200, r.text
    return r.json()


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_the_desk_opens_with_the_most_urgent_caller_first():
    got = desk()
    assert got["counts"] == {"calls": 16, "callback": 7, "ask": 2, "lawyer": 2, "declined": 5}
    # Both are due today. T-04 may already be running out, so it sorts by its earliest possible last day.
    assert [r["id"] for r in got["rows"][:3]] == ["T-04", "T-01", "T-13"]


def test_one_call_a_day_costs_a_caller_and_two_do_not():
    slow, fast = desk(per_day=1)["plan"], desk(per_day=2)["plan"]
    assert slow["needed"] == 2
    assert [s["id"] for s in slow["slots"] if s["late"]] == ["T-01"]
    assert not any(s["late"] for s in fast["slots"])


def test_a_persons_decision_leaves_the_plan_and_two_visitors_do_not_meet():
    mine = desk(decisions={"T-05": "keep", "T-07": "callback"})
    planned = [s["id"] for s in mine["plan"]["slots"]]
    assert "T-05" not in planned
    # T-07 has no open deadline: it is called after everybody who has one, and is not late.
    assert planned[-1] == "T-07" and mine["plan"]["slots"][-1]["late"] is False
    assert "T-05" in [s["id"] for s in desk()["plan"]["slots"]]


def test_answer_travels_with_the_request():
    got = client.post("/api/check", json={"call_id": "T-16", "as_of": DAY, "answers": {"when": "2023-03-20"}}).json()
    assert got["result"]["verdict"] == "callback" and got["result"]["due"] == "2027-03-20"
    assert "March 20, 2027" in got["note"] and "plates" not in got["note"]


@pytest.mark.parametrize("body, says", [
    ({"call_id": "nope", "as_of": DAY}, "no call"),
    ({"as_of": DAY}, "transcript"),
    ({"own": {"text": "   ", "reason": "too_old", "called": DAY}, "as_of": DAY}, "transcript"),
    ({"own": {"text": "A: Hello?", "reason": "too_old", "called": DAY}, "as_of": DAY}, "caller"),
    ({"own": {"text": "C: x" * 9000, "reason": "too_old", "called": DAY}, "as_of": DAY}, "long"),
    ({"call_id": "T-16", "as_of": DAY, "answers": {"when": "soon"}}, "full date"),
    ({"call_id": "T-16", "as_of": DAY, "answers": {"when": "2030-01-01"}}, "after the call"),
    ({"call_id": "T-16", "as_of": "0001-01-01"}, "date"),
    ({"call_id": "T-16", "as_of": "9999-12-31"}, "date"),
])
def test_wrong_input_gets_a_sentence(body, says):
    r = client.post("/api/check", json=body)
    assert r.status_code == 422 and says in r.json()["message"], r.text


def test_own_call():
    own = {"text": "Agent: When?\nCaller: I fell on a city sidewalk in Queens on December 1, 2026 and broke my foot.",
           "reason": "no_injury", "called": DAY}
    got = client.post("/api/check", json={"own": own, "as_of": DAY}).json()["result"]
    assert (got["verdict"], got["due"]) == ("callback", "2027-03-01")


def test_a_pasted_wrong_reading_is_refused_and_the_verdict_stands():
    reading = [{"field": "when", "line": 4, "quote": "January 4, 2020"}]
    got = client.post("/api/check", json={"call_id": "T-01", "as_of": DAY, "reading": reading}).json()
    assert got["refused"] and got["result"]["due"] == "2027-01-04"


def test_without_a_model_the_rules_answer_and_say_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    got = client.post("/api/read", json={"call_id": "T-01"}).json()
    assert got["source"] == "rules" and "No model is connected" in got["note"] and got["reading"] is None


def test_dead_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = client.post("/api/read", json={"call_id": "T-01"}).json()
    assert got["source"] == "rules" and "did not answer" in got["note"]


@pytest.mark.parametrize("change", [{"status": 500}, {"content": "I cannot help"}, {"raw": "<html>"}, {"raw": "[]"},
                                    {"content": "{\"facts\": 3}"}, {"raw": '{"choices": []}'}, {"content": None}])
def test_a_gateway_that_talks_nonsense(gateway, change):
    gateway[1].update(change)
    got = client.post("/api/read", json={"call_id": "T-01"}).json()
    assert got["source"] == "rules" and got["reading"] is None


def test_model_reading_is_checked_and_names_are_masked(gateway):
    seen, reply = gateway
    # The model finds the date the plain rules miss, and invents a lawyer.
    text = "C: Dana Frost here. I broke my leg in a wreck in Nashville, February third, no wait, it was 2/5/2026."
    facts = [{"field": "when", "line": 1, "quote": "2/5/2026"}, {"field": "lawyer", "line": 1, "quote": "I have a lawyer"}]
    reply["content"] = "```json\n" + json.dumps({"facts": facts}) + "\n```"
    own = {"text": text, "reason": "too_old", "called": DAY, "caller": "Dana Frost"}
    got = client.post("/api/read", json={"own": own}).json()
    assert got["source"] == "model"
    assert "Dana" not in json.dumps(seen[0]) and "[name]" in json.dumps(seen[0])
    after = client.post("/api/check", json={"own": own, "as_of": DAY, "reading": got["reading"]}).json()
    assert after["result"]["due"] == "2027-02-05"
    assert [r["field"] for r in after["refused"]] == ["Lawyer on the case now"]


def test_model_calls_are_capped(gateway, monkeypatch):
    monkeypatch.setattr(model, "DAY_CAP", 0)
    got = client.post("/api/read", json={"call_id": "T-01"}).json()
    assert got["source"] == "rules" and "used up" in got["note"]


def test_score_counts_the_miss_it_makes():
    got = client.post("/api/score", json={}).json()
    ask, trust = got["ask"], got["trust"]
    assert (ask["wrong"], ask["found"], ask["missed"]) == (17, 16, ["P-18"])
    assert trust["found"] < ask["found"]
    assert got["advice"]["go"] is False
    assert client.post("/api/score", json={"allowed_misses": 1}).json()["advice"]["go"] is True


def test_a_better_reading_changes_the_score():
    reading = {"P-18": [{"field": "when", "line": 4, "quote": "this January"}]}
    got = client.post("/api/score", json={"readings": reading}).json()
    assert got["ask"]["missed"] == [] and got["advice"]["go"] is True


def test_unknown_api_path_is_json():
    assert client.get("/api/nope").status_code == 404


def test_a_call_with_endless_contradictions_is_refused_fast():
    ages = " ".join(f"He was {n}." for n in range(2, 18))
    years = " ".join(f"The crash happened in {y}." for y in range(1990, 2026))
    shares = " ".join(f"I was {n} percent at fault." for n in range(1, 60))
    places = "City bus, county bus, state truck, post office in Texas, Florida, Georgia, New York, Tennessee, California."
    own = {"text": f"C: {years} {ages} {shares} {places} I fell. My son was hurt.", "reason": "too_old", "called": DAY}
    r = client.post("/api/check", json={"own": own, "as_of": DAY})
    assert r.status_code == 422 and "one accident" in r.json()["message"]


def test_broken_json_gets_a_sentence():
    r = client.post("/api/check", content=b"{bad", headers={"content-type": "application/json"})
    assert r.status_code == 422 and "JSON" in r.json()["message"]


def test_an_address_that_does_not_exist_leads_to_the_start_page():
    r = client.get("/nope", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/"
    assert "message" in client.get("/api/nope").json()


def test_the_page_can_name_each_answer():
    options = client.get("/api/setup").json()["options"]
    assert options["lawyer"]["none"] == "No lawyer now" and options["fault"]["100"] == "The caller alone"
