import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from slaaudit.main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def month(**changes):
    s = client.get("/api/sample").json()
    return {"contract": s["contract"], "cases": s["cases"], "events": s["events"], **changes}


def confirm(rows, case):
    return [{**{k: v for k, v in r.items() if k not in ("quote", "found_by")},
             "proof": "confirmed" if r["case"] == case else "claimed"} for r in rows]


def test_the_guided_path():
    first = client.post("/api/review", json=month()).json()
    assert (first["totals"]["contest"], first["totals"]["credit"]) == (8, 5700)
    assert (first["totals"]["reported_percent"], first["totals"]["contract_percent"]) == (96.6, 84.5)
    worst = first["cases"][0]
    assert (worst["id"], worst["reported"]["escalate"], worst["escalate"]["minutes"]) == ("MC-1127", 27, 7 * 60 + 57)
    reply = client.get("/api/sample").json()["reply"]
    rows = client.post("/api/reply", json=month(reply=reply)).json()["rows"]
    after = client.post("/api/review", json=month(evidence=confirm(rows, "MC-1150"))).json()
    assert (after["totals"]["contest"], after["totals"]["credit"]) == (7, 3800)
    letter = client.post("/api/letter", json=month(evidence=confirm(rows, "MC-1150"))).json()
    assert "MC-1150" not in letter["text"] and "3,800" in letter["text"]
    assert letter["source"] == "Plain letter (no model)"


def test_the_split_moves_with_cover_and_automation():
    def taken(**settings):
        rows = client.post("/api/review", json=month(settings=settings)).json()["plan"]["types"]
        return {r["alert_type"] for r in rows if r["advice"] == "take_back"}
    ai_type = "AI assistant granted drive access"
    assert ai_type in taken()
    assert len(taken(after_hours_cover=True)) == 3 and ai_type not in taken(after_hours_cover=True)
    assert ai_type in taken(after_hours_cover=True, automation_percent=50)


def test_one_visitors_changes_never_reach_another():
    client.post("/api/review", json=month(clauses={"pause_needs": "any_pause"}))
    assert client.post("/api/review", json=month()).json()["totals"]["contest"] == 8


@pytest.mark.parametrize("change,status,message", [
    ({"events": "case,time\nA,1\n"}, 422, "Event log: column"),
    ({"cases": ""}, 422, "Monthly report"),
    ({"contract": "monthly_fee: 1"}, 422, "clock.starts_at is missing"),
    ({"clauses": {"pause_needs": "never"}}, 422, "clock.pause_needs"),
    ({"clauses": {"made_up": "x"}}, 422, "clock.made_up"),
    ({"evidence": [{"case": "MC-1150", "proof": ""}]}, 422, "Evidence 1"),
    ({"evidence": [{"case": "MC-1", "proof": "claimed"}]}, 422, "Evidence 1: case MC-1"),
])
def test_wrong_input_is_explained(change, status, message):
    r = client.post("/api/review", json=month(**change))
    assert r.status_code == status and message in r.json()["detail"]


def test_a_number_json_cannot_hold_is_refused():
    body = json.dumps(month(settings={"hours_per_week": float("nan")}))
    r = client.post("/api/review", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "hours_per_week"


def test_too_large_a_body_is_refused_before_it_is_read():
    assert client.post("/api/review", content=b"x" * 3_000_001).status_code == 413
    assert client.post("/api/review", content=(b"x" for _ in range(3))).status_code == 411


def test_nothing_to_contest_means_no_letter():
    lenient = {"starts_at": "case_opened", "automatic_ack_counts": True, "pause_needs": "any_pause",
               "downgrades_count": "always"}
    m = month(clauses=lenient)
    left = client.post("/api/review", json=m).json()
    ids = [c["id"] for c in left["cases"] if c["outcome"] == "contest"]
    assert ids == ["MC-1139", "MC-1148", "MC-1150"], "no reading of the clock excuses these three"
    m["cases"] = "\n".join(line.replace(",yes", ",no") if line.split(",")[0] in ids else line
                           for line in m["cases"].splitlines())
    assert client.post("/api/letter", json=m).status_code == 409


def test_a_dead_model_address_still_gives_an_answer(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/letter", json=month())
    assert r.status_code == 200 and r.json()["note"] == "The model did not answer."


@pytest.mark.parametrize("body", [b"not json", b"{}", b'{"choices": []}', b'{"choices":[{"message":{"content":null}}]}',
                                  b"[]"])
def test_a_broken_model_answer_still_gives_a_letter(monkeypatch, body):
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    r = client.post("/api/letter", json=month())
    server.shutdown()
    server.server_close()
    assert r.status_code == 200 and "MC-1127" in r.json()["text"]
    assert asked[0][0] == "/v1/chat/completions" and asked[0][1]["messages"][0]["role"] == "system"
