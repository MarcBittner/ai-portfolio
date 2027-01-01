import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from pickup import labels
from pickup.app import app
from pickup.chart import CHART
from pickup.compare import sign_test

client = TestClient(app)


def test_health():
    assert client.get("/health").status_code == 200


def test_every_state_event_and_step_in_the_file_has_plain_words():
    assert set(CHART.states) - {"on_call"} <= set(labels.STATES)
    assert {e for s in CHART.states.values() for e in s.on} <= set(labels.EVENTS)
    assert {d for s in CHART.states.values() for d in s.sends} <= set(labels.STEPS)


def test_the_diagram_holds_every_state_of_the_file():
    lanes = client.get("/api/chart").json()["lanes"]
    drawn = {box["state"] for lane in lanes for box in lane}
    assert drawn == set(CHART.leaves())


def test_a_run_of_the_starting_setting_mends_and_breaks_nothing():
    run = client.get("/api/run", params={"listen": 1.5}).json()
    assert run["mended"] == run["broken"] == [] and run["verdict"] == "same"
    assert [t["calls"] for t in run["tables"]] == [30, 30]


def test_another_setting_names_each_changed_call_with_a_reason():
    run = client.get("/api/run", params={"listen": 4}).json()
    changed = run["mended"] + run["broken"]
    assert changed and all(c["reason"] and c["clinic"] and c["from"] != c["to"] for c in changed)


def test_mistakes_are_counted_per_kind_and_add_up():
    for table in client.get("/api/run", params={"listen": 0.5}).json()["tables"]:
        assert [r["kind"] for r in table["rows"]] == ["menu", "hold", "voicemail", "person"]
        for r in table["rows"]:
            assert r["stretches"] == r["right"] + r["as_person"] + r["as_machine"] + r["unnamed"]


def test_too_few_changes_cannot_be_told_from_chance():
    assert sign_test(3, 0) > 0.05 > sign_test(8, 0)
    assert sign_test(0, 0) == 1.0


@pytest.mark.parametrize("path", ["/api/call/1?listen=9", "/api/call/1?listen=1.6", "/api/call/99", "/api/run?listen=0"])
def test_values_outside_the_offered_ones_are_refused(path):
    assert client.get(path).status_code in (404, 422)


def test_without_a_gateway_the_sentences_are_the_recorded_ones(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sources = {a["source"] for a in client.get("/api/call/2").json()["actions"] if a["sentence"]}
    assert sources == {"recorded"}


def test_a_dead_gateway_falls_back_to_the_recorded_sentences(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    body = client.get("/api/call/2").json()
    assert {a["source"] for a in body["actions"] if a["sentence"]} == {"recorded"}


def test_a_live_sentence_with_a_patient_name_is_refused(monkeypatch):
    class Gateway(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"choices": [{"message": {"content": "Calling about Rowan Ellery."}}]}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    actions = client.get("/api/call/2").json()["actions"]
    server.shutdown()
    said = [a for a in actions if a["sentence"]]
    assert said[0]["source"] == "rule" and "Rowan" not in said[0]["sentence"]
    assert said[-1]["source"] == "live" and said[-1]["state"] == "request_records"
