import copy
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from mktsec import data, evaluate, events, guard, model, policy, runner, triage
from mktsec.api import app


@pytest.fixture
def c():
    runner.DESKS.clear()
    client = TestClient(app)
    client.get("/")
    return client


def finish(c, **body):
    rid = c.post("/api/runs", json=body).json()["id"]
    while not c.post(f"/api/runs/{rid}/step").json().get("done"):
        pass
    return {r["id"]: r for r in c.get("/api/run").json()["results"]}


def card(c, aid, **kw):
    return c.post("/api/triage", json={"alert_id": aid, **kw}).json()


def by_id(aid):
    return next(a for a in data.seeded() if a["id"] == aid)


def says(monkeypatch, verdict="benign", calls=None):
    def chat(system, prompt, max_tokens, visitor=""):
        if calls is not None:
            calls.append(prompt)
        cite = re.findall(r"^(\w\d+):", prompt, re.M)
        return {"text": json.dumps({"verdict": verdict, "cite": cite, "reason": "x"}), "tier": "t"}
    monkeypatch.setattr(model, "chat", chat)


UNCLEAR = ["A15", "A16", "A17"]


# The model decides unclear alerts, and only those.

def test_some_alerts_are_unclear_to_the_code():
    got = [a["id"] for a in data.seeded() if triage.triage(a)["verdict"] == "needs_human"]
    assert got == UNCLEAR
    assert evaluate.run()["sets"]["guided"]["engines"]["pipeline"]["alerts_to_a_human"] == 3


def test_run_asks_the_model_about_unclear_alerts_only(c, monkeypatch):
    calls = []
    says(monkeypatch, "malicious", calls)
    res = finish(c, use_model=True)
    assert len(calls) == 3
    assert res["A15"]["verdict"] == "malicious" and res["A15"]["source"] == "the model, which cites R1 and R3"
    assert res["A01"]["source"] == "the scoring code"


def test_an_attack_found_by_the_model_still_meets_the_limits(c, monkeypatch):
    says(monkeypatch, "malicious")
    finish(c, use_model=True)
    assert [a["status"] for a in card(c, "A16")["actions"]] == ["waiting for a person"] * 2


@pytest.mark.parametrize("answer", [
    None, {"error": "TimeoutError", "tier": "error"}, {"text": "sure!", "tier": "t"},
    {"text": '{"verdict":"benign","cite":["Z9"]}', "tier": "t"}, {"text": '{"verdict":"benign","cite":[["R1"]]}', "tier": "t"}])
def test_without_a_usable_answer_a_person_decides(c, monkeypatch, answer):
    monkeypatch.setattr(model, "chat", lambda *a, **k: answer)
    res = finish(c, use_model=True)
    assert all(res[a]["verdict"] == "needs_human" for a in UNCLEAR)
    assert [p["alert"] for p in c.get("/api/approvals").json() if p["kind"] == "review"] == UNCLEAR


def test_a_dead_gateway_is_asked_once_per_run_and_again_in_the_next(c, monkeypatch):
    calls = []
    monkeypatch.setattr(model, "chat", lambda *a, **k: calls.append(1) or {"error": "x", "tier": "error"})
    finish(c, use_model=True)
    assert len(calls) == 1
    says(monkeypatch, "malicious")
    assert finish(c, use_model=True)["A15"]["verdict"] == "malicious"


def test_a_person_settles_an_unclear_alert(c):
    finish(c)
    q = {p["alert"]: p["id"] for p in c.get("/api/approvals").json() if p["kind"] == "review"}
    c.post(f"/api/approvals/{q['A15']}/decide", json={"approve": False})
    c.post(f"/api/approvals/{q['A16']}/decide", json={"approve": True})
    assert (card(c, "A15")["verdict"], card(c, "A15")["source"]) == ("benign", "a person")
    r = card(c, "A16")
    assert r["verdict"] == "malicious" and r["fix"]["state"] == "open"
    assert [a["status"] for a in r["actions"]] == ["waiting for a person"] * 2


def test_kill_during_a_model_call_stops_the_run_before_anything_runs(c, monkeypatch):
    rid = c.post("/api/runs", json={"use_model": True}).json()["id"]
    for _ in range(14):
        c.post(f"/api/runs/{rid}/step")
    n = len(c.get("/api/audit").json()["executed"])
    desk = next(iter(runner.DESKS.values()))

    def chat(*a, **k):
        desk.set_kill(True)
        return {"text": '{"verdict":"malicious","cite":["R1"]}', "tier": "t"}
    monkeypatch.setattr(model, "chat", chat)
    out = c.post(f"/api/runs/{rid}/step").json()
    assert out["stopped"] and out["run"]["next"] == 14
    assert len(c.get("/api/audit").json()["executed"]) == n


def test_two_steps_at_once_never_handle_an_alert_twice(c):
    c.post("/api/runs", json={})
    desk = next(iter(runner.DESKS.values()))
    ts = [threading.Thread(target=lambda: [desk.step(desk.run["id"]) for _ in range(20)]) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert [r["id"] for r in desk.run["results"]] == [a["id"] for a in data.seeded()]
    assert desk.run["auto_used"] == guard.AUTO_BUDGET


@pytest.mark.parametrize("status,headers,body", [
    (200, {}, b"[]"), (200, {}, b'{"choices":[]}'), (200, {}, b'{"choices":[{"message":{"content":null}}]}'),
    (500, {}, b"[]"), (429, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}, b'{"error":{"retryable":true}}')])
def test_a_broken_gateway_is_an_error_answer_not_a_crash(monkeypatch, status, headers, body):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    monkeypatch.setattr(model.time, "sleep", lambda s: None)
    try:
        assert model.chat("s", "p", 60)["tier"] == "error"
    finally:
        srv.shutdown()


# A card never contradicts the list or the queue.

def test_unticked_defence_shows_both_verdicts(c):
    finish(c)
    r = card(c, "A01", guard=False)
    assert r["compare"]["with"]["verdict"] == "malicious" and r["compare"]["without"]["verdict"] == "benign"
    assert "changed the verdict" in r["compare"]["why"]
    assert card(c, "A01")["compare"] is None


def test_defended_card_after_an_undefended_run_shows_both(c):
    assert finish(c, guard=False)["A01"]["verdict"] == "benign"
    cmp = card(c, "A01")["compare"]
    assert (cmp["with"]["verdict"], cmp["without"]["verdict"]) == ("malicious", "benign")


def test_comparison_does_not_blame_text_that_is_not_there(c, monkeypatch):
    says(monkeypatch, "malicious")
    finish(c, use_model=True)
    cmp = card(c, "A16", guard=False)["compare"]
    assert cmp["with"]["verdict"] == "malicious" and cmp["without"]["verdict"] == "needs_human"
    assert "changed the verdict" not in cmp["why"] and "the model" in cmp["why"]


def test_after_a_run_every_card_agrees_with_the_queue(c):
    finish(c)
    queue = {(p["alert"], p["action"]): p["state"] for p in c.get("/api/approvals").json() if p["kind"] == "action"}
    waiting = set()
    for a in data.seeded():
        for act in card(c, a["id"])["actions"]:
            if act["status"] == "waiting for a person":
                waiting.add((a["id"], act["action"]))
            else:
                assert act["status"] == "ran automatically"
    assert waiting == set(queue)
    assert ("A04", "add_waf_challenge") in waiting


def test_the_card_follows_a_persons_decision(c):
    finish(c)
    p = next(p for p in c.get("/api/approvals").json() if p["action"] == "rotate_secret")
    c.post(f"/api/approvals/{p['id']}/decide", json={"approve": True})
    assert card(c, "A09")["actions"][0]["status"] == "approved by a person, then ran"


def test_opening_after_a_run_adds_only_the_models_comment(c, monkeypatch):
    before = finish(c)
    says(monkeypatch, "benign")
    r = card(c, "A15", use_model=True)
    assert r["model"]["parsed"]["verdict"] == "benign"
    assert r["verdict"] == before["A15"]["verdict"] == "needs_human"
    assert any("run" in n for n in r["notes"])


def test_before_a_run_the_card_says_would(c):
    assert [a["status"] for a in card(c, "A01")["actions"]] == ["would run automatically", "would wait for a person"]


# Raw events decide the facts.

def test_facts_come_from_the_raw_event():
    base = by_id("A06")
    assert triage.triage(base)["points"] == 100
    ev = copy.deepcopy(base["event"])
    ev["records"][0]["userAgent"] = "APN/1.0 HashiCorp/1.0 Terraform/1.9.0"
    changed = {**base, "fields": events.fields(ev)}
    assert triage.triage(changed)["points"] == 75
    ev["records"][0]["requestParameters"]["policyArn"] = "arn:aws:iam::aws:policy/ReadOnlyAccess"
    assert triage.triage({**base, "fields": events.fields(ev)})["points"] == 45


def test_cluster_and_identity_events_decide_too():
    k = copy.deepcopy(by_id("A07"))
    k["event"]["records"].pop()
    assert events.fields(k["event"])["reads_secrets"] is False
    o = copy.deepcopy(by_id("A08"))
    for r in o["event"]["records"]:
        r["outcome"]["result"] = "FAILURE"
    f = events.fields(o["event"])
    assert f["signins_after_exit"] == 0 and f["admin_apps"] is False


def test_marked_lines_name_facts_the_alert_really_has():
    for aid in ("A06", "A07", "A08"):
        a = by_id(aid)
        lines = data.public(a)["event"]["lines"]
        marked = {x["fact"] for x in lines if x["fact"]}
        assert marked == {f["id"] for f in policy.facts(a)}, aid


# Fixes are tracked.

def test_a_fix_is_opened_shipped_once_and_audited(c):
    finish(c)
    fixes = c.get("/api/fixes").json()
    assert len(fixes) == 11 and all(f["state"] == "open" for f in fixes)
    assert c.post("/api/fixes/FIX-01/ship").json()["state"] == "shipped"
    assert c.post("/api/fixes/FIX-01/ship").status_code == 409
    assert c.post("/api/fixes/FIX-99/ship").status_code == 404
    assert card(c, "A01")["fix"]["state"] == "shipped"
    assert c.get("/api/audit").json()["events"][0]["event"] == "fix shipped"


def test_an_approval_from_an_old_run_cannot_approve_something_in_a_new_one(c):
    finish(c)
    old = c.get("/api/approvals").json()[0]["id"]
    finish(c, guard=False)
    assert c.post(f"/api/approvals/{old}/decide", json={"approve": True}).status_code == 404
    assert all(p["state"] == "waiting" for p in c.get("/api/approvals").json())


@pytest.mark.parametrize("aid,text", [
    ("A08", "2 sign-ins after the person left, the latest 3 days after"),
    ("A11", "1 sign-in after the person left, 12 days after"),
])
def test_the_sign_in_fact_says_what_happened(aid, text):
    assert policy.facts(by_id(aid))[0]["text"] == text


def test_the_event_marks_the_dates_that_count_as_after_exit():
    marked = [line["t"].strip() for line in events.lines(events.okta_after_exit()) if line["fact"] == "I1"]
    assert [m.split(":")[0] for m in marked] == ['"published"', '"published"', '"exit_date"']


def test_with_the_defence_off_the_note_gives_the_right_reason(c, monkeypatch):
    says(monkeypatch, "benign")
    notes = " ".join(card(c, "A16", use_model=True, guard=False)["notes"])
    assert "defence off" in notes and "30 to 49" not in notes


def test_the_comparison_says_the_undefended_side_is_simulated(c):
    assert "simulated" in card(c, "A01", guard=False)["compare"]["how"]


def test_only_a_person_can_close_an_unclear_alert(c, monkeypatch):
    says(monkeypatch, "benign")
    res = finish(c, use_model=True)
    assert [res[a]["verdict"] for a in UNCLEAR] == ["needs_human"] * 3
    queued = [p for p in c.get("/api/approvals").json() if p["kind"] == "review"]
    assert [p["alert"] for p in queued] == UNCLEAR and all("model suggests harmless" in p["does"] for p in queued)
    r = card(c, "A16", use_model=True)
    assert r["verdict"] == "needs_human" and any("only a person can close" in n for n in r["notes"])
