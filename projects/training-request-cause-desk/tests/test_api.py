import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from causedesk.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def board(requests, **settings):
    r = client.post("/api/queue", json={"requests": requests, "settings": settings})
    assert r.status_code == 200, r.text
    return r.json()


def decisions(q):
    return {a["id"]: a["decision"] for a in q["assessments"]}


def test_the_guided_path():
    s = client.get("/api/sample").json()
    requests, follow = s["requests"], s["follow_ups"]
    q = board(requests)
    assert decisions(q) == {"refunds": "fix", "discovery": "not_ready", "lockout": "build", "supplier": "not_ready",
                            "one-to-ones": "fix_then_build", "phishing": "no_gap"}
    assert (q["asked"], q["backed"], q["held"]) == (1420, 320, 260)

    csv = client.post("/api/checks", json={"csv": requests[1]["csv"], "sheet": follow["discovery"]["text"]}).json()["csv"]
    requests[1]["csv"] = csv
    q = board(requests)
    assert decisions(q)["discovery"] == "practice"
    # Safety work takes 320 of 360 hours first, so the 60 hour session waits although it returns more per hour.
    fits = {i["id"]: i["fits"] for i in q["items"]}
    assert (fits["lockout"], fits["discovery"]) == (True, False)
    assert {i["id"]: i["fits"] for i in board(requests, capacity_hours=380)["items"]}["discovery"] is True

    requests[3]["csv"] = follow["supplier"]["text"]
    assert decisions(board(requests))["supplier"] == "job_aid"


def test_sample_is_the_same_every_time():
    assert client.get("/api/sample").json() == client.get("/api/sample").json()


def test_bad_input_is_named_and_never_a_server_error():
    r = client.get("/api/sample").json()["requests"][0]
    for change, word in [({"csv": "a,b"}, "person"), ({"target": 0}, "Target in percent must be more than 0"),
                         ({"audience": -1}, "People in the audience must be 1 or more"),
                         ({"audience": 1.5}, "People in the audience must be a whole number"),
                         ({"course_hours": ""}, "Design hours asked must be a whole number"),
                         ({"seat_minutes": 9999}, "Minutes per learner must be 6000 or less"),
                         ({"notes": "x" * 20_001}, "Interview notes can have at most 20000 characters"),
                         ({"csv": "person,opportunities,correct\nA,\u0663,1"}, "line 2"), ({"title": ""}, "Name of the request is empty")]:
        got = client.post("/api/queue", json={"requests": [r | change]})
        assert got.status_code == 422 and word in got.json()["detail"]
    assert client.post("/api/queue", json={"requests": [r, r]}).status_code == 422
    assert client.post("/api/checks", json={"csv": r["csv"], "sheet": ""}).status_code == 422
    assert client.post("/api/notes", json={"notes": " "}).status_code == 422
    assert client.post("/api/notes", content=b"x" * 2_100_000).status_code == 413
    assert client.post("/api/queue", json={"requests": []}).status_code == 200


def test_evidence_that_is_not_in_the_notes_is_ignored():
    r = client.get("/api/sample").json()["requests"][0]
    fake = {"cause": "goals", "direction": "for", "quote": "We are paid per call.", "speaker": "x", "own_work": True,
            "source": "model", "keep": True}
    assert board([r | {"evidence": [fake]}])["assessments"][0]["evidence"] == []


@pytest.mark.parametrize("status, body", [(500, {}), (200, {"choices": []}), (200, {"x_tier": "offline"}),
                                          (200, {"choices": [{"message": {"content": None}}]})])
def test_a_broken_gateway_gives_the_plain_answer(monkeypatch, status, body):
    class Gateway(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    try:
        r = client.get("/api/sample").json()["requests"][0]
        got = client.post("/api/notes", json={"notes": r["notes"]}).json()
        assert not got["used_model"] and got["evidence"]
        got = client.post("/api/reply", json={"request": r}).json()
        assert not got["used_model"] and "Do not build the course" in got["text"]
    finally:
        server.shutdown()
