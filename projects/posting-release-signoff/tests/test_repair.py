import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import SAMPLES
from fastapi.testclient import TestClient

from postdrill import model
from postdrill.engine import DrillError, drill
from postdrill.main import app
from postdrill.release import parse
from postdrill.repair import EDITS, by_rules, check_proposal

web = TestClient(app)


def sections(text):
    return {k: parse(text).body[k] for k in ("migrate", "new", "rollback")}


@pytest.fixture(scope="module")
def repaired():
    return by_rules(parse((SAMPLES / "1-as-submitted.sql").read_text()))


def test_rules_find_all_four_edits_for_round_1(repaired):
    _, edits, result = repaired
    assert edits == list(EDITS)
    assert result.passes() and result.total > 400


def test_rules_need_only_two_edits_for_round_2_and_one_is_not_enough(round2):
    _, edits, _ = by_rules(parse(round2))
    assert edits == list(EDITS[:2])
    for edit in EDITS[:2]:
        candidate = edit.apply(parse(round2))
        assert not drill(candidate, stop_at_first=True).passes()


def test_rules_leave_the_running_version_alone(round1, repaired):
    fixed = repaired[0]
    assert fixed.body["old"] == parse(round1).body["old"]
    assert fixed.body["schema"] == parse(round1).body["schema"]


def test_rules_admit_they_have_no_repair_for_a_rename(rename):
    assert by_rules(parse(rename)) is None


def test_running_out_of_time_is_not_reported_as_no_repair(round1):
    with pytest.raises(DrillError, match="ran out of time"):
        by_rules(parse(round1), seconds=0)


def test_a_correct_proposal_is_taken(round1, safe):
    _, result, why = check_proposal(parse(round1), sections(safe))
    assert result.passes() and why == ""


@pytest.mark.parametrize("change,why", [
    (lambda p: p | {"new": p["new"].replace("PUBLISH;", "")}, "dropped part of the release: publish"),
    (lambda p: p | {"migrate": p["migrate"] + "\nDROP INDEX ledger_entry_once;"}, "still fails"),
    (lambda p: p | {"new": "hello"}, "does not run"),
    (lambda p: {"new": p["new"]}, "three sections"),
    (lambda p: p | {"rollback": "-- @check x\nSELECT 1;"}, "add sections"),
    (lambda p: ["no"], "three sections"),
])
def test_a_wrong_proposal_is_thrown_out(round1, safe, change, why):
    fixed, _, reason = check_proposal(parse(round1), change(sections(safe)))
    assert fixed is None and why in reason


@pytest.fixture
def gateway(monkeypatch):
    """A real HTTP server in the model's place; the test sets what it says."""
    said = {"status": 200, "content": ""}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            body = json.dumps({"model": "test-model", "choices": [{"message": {"content": said["content"]}}]}).encode()
            self.send_response(said["status"])
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    model._calls.clear()
    yield said
    server.shutdown()


def test_model_repair_is_used_when_it_passes(gateway, round1, safe):
    gateway["content"] = "```json\n" + json.dumps(sections(safe) | {"summary": "Kept the index."}) + "\n```"
    r = web.post("/api/repair", json={"text": round1}).json()
    assert (r["source"], r["label"], r["summary"]) == ("model", "test-model", "Kept the index.")
    assert r["result"]["plans"]["rolling"]["forward"]["failed"] == 0


def test_model_repair_that_fails_the_drill_falls_back_to_rules(gateway, round1, round2):
    gateway["content"] = json.dumps(sections(round2) | {"summary": "Now completely safe."})
    r = web.post("/api/repair", json={"text": round1}).json()
    assert r["source"] == "rules" and "thrown out because it still fails" in r["note"]
    assert r["result"]["plans"]["rolling"]["forward"]["failed"] == 0


@pytest.mark.parametrize("status,content", [(500, ""), (200, "I cannot help"), (200, "{broken"), (200, None)])
def test_a_broken_model_never_breaks_the_page(gateway, rename, status, content):
    gateway.update(status=status, content=content)
    r = web.post("/api/repair", json={"text": rename})
    assert r.status_code == 200 and r.json()["source"] == "none" and r.json()["note"]


def test_model_calls_have_an_hourly_limit(gateway, round2, monkeypatch):
    monkeypatch.setattr(model, "HOUR_CAP", 0)
    r = web.post("/api/repair", json={"text": round2}).json()
    assert "hourly limit" in r["note"] and r["source"] == "rules"
