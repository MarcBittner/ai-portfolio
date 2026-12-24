import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from resumegate.main import app


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def visitor():
    return TestClient(app, headers={"x-workspace": uuid.uuid4().hex})


def get(state, member, kind="credit"):
    return next(a for a in state["run"]["actions"] if a["member"] == member and a["kind"] == kind)


def test_the_guided_path_ends_with_everyone_paid_once():
    c = visitor()
    assert c.get("/api/runs/1/plain-retry").json()["over_cents"] == 6480
    st = c.post("/api/runs/1/resume", json={}).json()
    assert st["exit_code"] == 0 and st["run"]["status"] == "needs a person"
    a = get(st, "LC-1103")
    report = c.get(f"/api/runs/1/actions/{a['id']}/evidence").json()
    assert [r["amount_cents"] for r in report["rows"]] == [2790, 2790]
    c.post(f"/api/runs/1/actions/{a['id']}/outcome", json={"landed": True})
    a = get(st, "LC-1116")
    c.post("/api/runs/1/approve", json={"items": [{"id": a["id"], "digest": a["digest"]}]})
    st = c.post("/api/runs/1/resume", json={}).json()
    assert st["run"]["status"] == "finished" and st["run"]["audit"]["wrong"] == []
    assert st["run"]["audit"]["paid"] == 6 and st["run"]["audit"]["total_cents"] == 19470


def test_a_real_kill_leaves_a_run_that_recovers():
    c = visitor()
    st = c.post("/api/runs", json={"amenity": "Courts", "first_day": "2026-05-01", "last_day": "2026-05-06",
                                   "members": ["lc-1042", "LC-1057", "HS-2207"]}).json()
    assert st["run"]["status"] == "waiting for approval" and len(st["run"]["left_out"]) == 1
    assert c.post("/api/runs/2/resume", json={}).status_code == 409
    items = [{"id": a["id"], "digest": a["digest"]} for a in st["run"]["actions"] if a["kind"] == "credit"]
    c.post("/api/runs/2/approve", json={"items": items})
    st = c.post("/api/runs/2/resume", json={"kill": {"batch": 2, "landed": 1}}).json()
    assert st["exit_code"] == -9 and st["run"]["status"] == "interrupted"
    st = c.post("/api/runs/2/resume", json={}).json()
    assert get(st, "LC-1042", "message")["verdict"] == "wait"
    c.post("/api/clock?run=2", json={"minutes": 10})
    st = c.post("/api/runs/2/resume", json={}).json()
    assert st["run"]["status"] == "finished" and st["run"]["audit"]["wrong"] == []


def test_two_people_press_resume_at_once():
    c = visitor()
    c.get("/api/state")
    with ThreadPoolExecutor(4) as ex:
        codes = list(ex.map(lambda _: c.post("/api/runs/1/resume", json={}).status_code, range(4)))
    assert set(codes) <= {200, 409} and 200 in codes
    assert c.get("/api/state").json()["run"]["audit"]["wrong"] == []


def test_visitors_do_not_share_a_run_and_reset_brings_the_sample_back():
    a, b = visitor(), visitor()
    a.post("/api/runs/1/resume", json={})
    assert b.get("/api/state").json()["run"]["status"] == "interrupted"
    assert a.post("/api/reset", json={}).json()["run"]["status"] == "interrupted"


@pytest.mark.parametrize("path,body", [
    ("/api/runs", {"amenity": "Pool", "first_day": "soon", "last_day": "2026-05-06", "members": ["LC-1042"]}),
    ("/api/runs", {"amenity": "Courts", "first_day": "2026-05-01", "last_day": "2026-05-06", "members": []}),
    ("/api/policy", {"text": "Be nice."}), ("/api/clock", {"minutes": -5}),
    ("/api/runs/99/resume", {}), ("/api/runs/1/approve", {"items": [{"id": 999, "digest": "x"}]}),
    ("/api/members/LC-1042", {"dues_cents": -1, "pays": "till", "status": "active", "desk_credit": ""}),
])
def test_bad_input_is_a_clear_422(path, body):
    r = visitor().post(path, json=body)
    assert r.status_code == 422 and r.json()["detail"]


def test_other_tenants_member_cannot_be_edited():
    body = {"dues_cents": 1, "pays": "till", "status": "active", "desk_credit": ""}
    c = visitor()
    a, b = c.post("/api/members/HS-2207", json=body), c.post("/api/members/ZZ-1", json=body)
    assert a.status_code == b.status_code == 409
    assert a.json()["detail"].replace("HS-2207", "ZZ-1") == b.json()["detail"]


def test_policy_change_is_felt_by_the_paused_run():
    c = visitor()
    text = c.get("/api/state").json()["policy"]["text"]
    st = c.post("/api/policy", json={"text": text.replace("48 hours", "12 hours")}).json()
    assert get(st, "LC-1088")["verdict"] == "reapprove" and get(st, "LC-1057")["verdict"] == "ask_person"


def test_own_journal_round_trip_and_errors():
    c = visitor()
    j = c.get("/api/runs/1/journal").json()
    mine = {a["id"]: a["verdict"] for a in c.post("/api/check", json=j).json()["actions"]}
    screen = {f"{a['kind']}-{a['member']}": a["verdict"] for a in c.get("/api/state").json()["run"]["actions"]}
    assert mine == screen
    j["tools"]["gift_card.load"]["lookup"] = True
    assert {a["id"]: a["verdict"] for a in c.post("/api/check", json=j).json()["actions"]}["credit-LC-1103"] == "look_up"
    j["actions"][0]["tool"] = "fax"
    r = c.post("/api/check", json=j)
    assert r.status_code == 422 and "fax" in r.json()["detail"]


@pytest.mark.parametrize("change", ['"now": "9999-12-31T23:59"', '"now": "today"', '"now": "2026-05-15T12:00Z"',
                                    '"now": 1e999', '"actions": []', '"tools": {}'])
def test_broken_journals_get_a_422(change):
    c = visitor()
    body = json.loads(c.get("/api/runs/1/journal").text) | json.loads("{" + change + "}")
    r = c.post("/api/check", content=json.dumps(body), headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["detail"]


def test_absurd_numbers_and_ids():
    c = visitor()
    assert c.get("/api/state?run=99999999999999999999999").status_code == 422
    assert c.get("/api/state", headers={"x-workspace": "../../etc"}).status_code == 422
    assert c.post("/api/check", content=b"x" * 300_000).status_code == 413


class Gateway(BaseHTTPRequestHandler):
    reply = "{}"

    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"]))
        out = json.dumps({"model": "test-model", "choices": [{"message": {"content": self.reply}}]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *_):
        pass


def test_model_reads_the_policy_and_a_made_up_answer_is_dropped(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    c = visitor()
    text = c.get("/api/state").json()["policy"]["text"]
    good = {"min_days": {"value": 5, "quote": "closed for 5 days or more"},
            "percent": {"value": 50, "quote": "50 percent of daily dues"},
            "cap_cents": {"value": 7500, "quote": "No credit is larger than $75"},
            "approval_hours": {"value": 48, "quote": "valid for 48 hours"}}
    Gateway.reply = "```json\n" + json.dumps(good) + "\n```"
    assert c.post("/api/policy", json={"text": text}).json()["policy"]["reader"] == "test-model"
    Gateway.reply = json.dumps(good | {"percent": {"value": 100, "quote": "100 percent"}})
    p = c.post("/api/policy", json={"text": text}).json()["policy"]
    assert p["reader"] == "rules" and "not in the policy" in p["note"] and p["terms"]["percent"]["value"] == 50
    Gateway.reply = "Sure, all done"
    assert c.post("/api/policy", json={"text": text}).json()["policy"]["reader"] == "rules"
    server.shutdown()
    server.server_close()
    assert "did not answer" in c.post("/api/policy", json={"text": text}).json()["policy"]["note"]


def test_a_spent_hourly_limit_is_said_and_not_blamed_on_the_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr("resumegate.main.MODEL_CALLS_PER_HOUR", 0)
    c = visitor()
    text = c.get("/api/state").json()["policy"]["text"]
    p = c.post("/api/policy", json={"text": text}).json()["policy"]
    assert p["reader"] == "rules" and "model calls for this hour" in p["note"]
