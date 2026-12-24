"""The whole path over real HTTP: the agent, its journal and the CRM behind a time-out."""
import json
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest
import uvicorn


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    import os
    os.environ["TMPDIR"] = str(tmp_path_factory.mktemp("data"))
    from callagent import main
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    u = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=u.run, daemon=True)
    t.start()
    while not u.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    u.should_exit = True
    t.join(5)


names = iter(f"visitor{i:04d}" for i in range(9999))


@pytest.fixture
def web(server, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with httpx.Client(base_url=server, headers={"x-workspace": next(names)}, timeout=30, trust_env=False) as c:
        yield c


def state(web, call="harrow"):
    return web.get("/api/state", params={"call": call}).json()


def change(s, field):
    return next(c for c in s["changes"] if c["field"] == field)


def approve(web, s, field, value=""):
    r = web.post(f"/api/changes/{change(s, field)['id']}/decide", json={"action": "approve", "value": value})
    assert r.status_code == 200, r.text
    return r.json()


def crm_value(s, field):
    return next(r["value"] for r in s["record"] if r["field"] == field)


def test_first_screen_sorts_the_sample_call(web):
    s = state(web)
    assert {c["field"]: c["verdict"] for c in s["changes"]} == {
        "email_permission": "alone", "task": "alone", "close_date": "ask", "competitor": "ask", "amount": "ask", "stage": "ask"}
    assert change(s, "close_date")["others"][0]["value"] == "2027-02-12"
    assert s["reader"]["kind"] == "rules"


def test_choosing_the_other_date_also_changes_the_quote_behind_it(web):
    s = approve(web, state(web), "close_date", "2027-02-12")
    c = change(s, "close_date")
    assert c["quote"] == "Legal is slow. We will sign on February 12." and c["line"] == 3
    s = approve(web, s, "close_date", "2027-04-01")
    assert change(s, "close_date")["quote"] == "", "nobody said April 1, so no quote backs it"


def test_a_lost_answer_leaves_one_task_and_no_double(web):
    s = approve(web, state(web), "close_date", "2027-02-12")
    r = web.post("/api/save", json={"call_id": "harrow", "lose_answer": True})
    assert r.status_code == 424 and "Nobody knows yet" in r.json()["message"]
    s = state(web)
    assert change(s, "task")["state"] == "unknown"
    assert len(s["tasks"]) == 1, "the CRM did save it, only the answer was lost"
    assert web.post("/api/run", json={"call_id": "harrow"}).status_code == 409
    s = web.post("/api/save", json={"call_id": "harrow"}).json()
    assert change(s, "task")["state"] == "saved" and "not saved twice" in change(s, "task")["note"]
    assert len(s["tasks"]) == 1 and crm_value(s, "close_date") == "2027-02-12"
    assert crm_value(s, "amount") == "36000", "nobody approved the amount"


def test_reading_and_saving_the_same_call_again_adds_nothing(web):
    web.post("/api/save", json={"call_id": "mill"})
    s = web.post("/api/run", json={"call_id": "mill", "use_model": False}).json()
    assert web.post("/api/save", json={"call_id": "mill"}).status_code == 409
    assert len(s["tasks"]) == 2


def test_two_fast_clicks_save_once(web):
    state(web)
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: web.post("/api/save", json={"call_id": "mill"}), range(2)))
    assert codes == [200, 409] and len(state(web, "mill")["tasks"]) == 2


def test_an_edit_by_the_rep_is_not_overwritten(web):
    s = approve(web, state(web), "amount")
    web.post("/api/record", json={"call_id": "harrow", "deal": "D-101", "field": "amount", "value": "45000"})
    s = web.post("/api/save", json={"call_id": "harrow"}).json()
    assert change(s, "amount")["state"] == "conflict" and "$45,000" in change(s, "amount")["note"]
    assert crm_value(s, "amount") == "45000"
    approve(web, s, "amount")
    assert crm_value(web.post("/api/save", json={"call_id": "harrow"}).json(), "amount") == "48000"


def test_undo_restores_the_value_and_takes_the_right_away(web):
    s = web.post("/api/save", json={"call_id": "mill"}).json()
    assert crm_value(s, "close_date") == "2027-01-28"
    s = web.post(f"/api/changes/{change(s, 'close_date')['id']}/undo").json()
    assert crm_value(s, "close_date") == "2027-02-26"
    row = next(f for f in s["scores"]["rules"]["fields"] if f["field"] == "close_date")
    assert (row["right"], row["wrong"], row["alone"]) == (11, 2, False)  # 11 of 13 is 85%


def test_the_rule_moves_the_line(web):
    s = web.post("/api/rules", json={"call_id": "harrow", "min_right": 65, "min_cases": 8}).json()
    assert change(s, "competitor")["verdict"] == "alone"
    s = web.post("/api/rules", json={"call_id": "harrow", "min_right": 95, "min_cases": 8}).json()
    assert change(s, "task")["verdict"] == "ask"
    assert web.post("/api/rules", json={"min_right": 0, "min_cases": 8}).status_code == 422


def test_refused_changes_cannot_be_approved(web):
    s = state(web, "quarry")
    assert change(s, "stage")["verdict"] == "refused"
    assert web.post(f"/api/changes/{change(s, 'stage')['id']}/decide", json={"action": "approve"}).status_code == 409


def test_own_call(web):
    own = {"title": "Mine", "date": "2027-02-01", "deal": "D-103", "ours": "Sam",
           "text": "Sam: Hello\nDana: We will sign on March 2.\nSam: I will send the form by February 5."}
    r = web.post("/api/calls", json=own)
    assert r.status_code == 201 and {c["field"]: c["verdict"] for c in r.json()["changes"]} == {
        "close_date": "alone", "task": "alone"}
    for bad in ({"text": ""}, {"text": "no speaker here"}, {"ours": "Nobody"}, {"date": "yesterday"}, {"deal": "D-9"},
                {"text": "x" * 20001}):
        r = web.post("/api/calls", json=own | bad)
        assert r.status_code == 422 and r.json()["message"]


def test_visitors_do_not_see_each_other(web, server):
    web.post("/api/save", json={"call_id": "mill"})
    with httpx.Client(base_url=server, headers={"x-workspace": "someoneelse"}, trust_env=False) as other:
        assert state(other, "mill")["tasks"] == []


def test_the_crm_needs_the_token(web):
    assert web.get("/crm/visitor0001/deals/D-101").status_code == 401


class Model(BaseHTTPRequestHandler):
    answer, seen = "", []

    def do_POST(self):
        Model.seen.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
        body = json.dumps({"choices": [{"message": {"content": Model.answer}}], "x_label": "test model"}).encode()
        self.send_response(200)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def model(monkeypatch, web):
    s = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{s.server_port}")
    yield Model
    s.shutdown()


def test_an_untested_model_saves_no_date_alone_and_an_invented_quote_is_refused(web, model):
    model.answer = json.dumps({"changes": [
        {"field": "close_date", "value": "2027-01-28", "quote": "We will sign on January 28."},
        {"field": "amount", "value": "99000", "quote": "The price is $99,000."}]})
    s = web.post("/api/run", json={"call_id": "mill"}).json()
    assert s["reader"] == {"kind": "model", "name": "test model", "note": ""}
    assert change(s, "close_date")["verdict"] == "ask" and "not been tested" in change(s, "close_date")["why"][0]
    assert change(s, "amount")["verdict"] == "refused"


def test_testing_the_model_scores_it_on_the_same_calls(web, model):
    model.answer = '{"changes":[]}'
    s = web.post("/api/test-model").json()
    row = next(f for f in s["scores"]["model"]["fields"] if f["field"] == "close_date")
    assert (row["right"], row["wrong"], row["missed"], row["alone"]) == (0, 0, 11, False)


@pytest.mark.parametrize("answer", ["I am sorry", '{"changes": 1}'])
def test_a_useless_model_answer_falls_back_to_rules(web, model, answer):
    model.answer = answer
    s = web.post("/api/run", json={"call_id": "harrow"}).json()
    assert s["reader"]["kind"] == "rules" and "agreed form" in s["reader"]["note"] and len(s["changes"]) == 6
    assert web.post("/api/test-model").status_code == 424


def test_a_dead_model_address_falls_back_to_rules(web, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    s = web.post("/api/run", json={"call_id": "harrow"}).json()
    assert s["reader"]["kind"] == "rules" and "could not be reached" in s["reader"]["note"]


def test_a_process_that_died_during_a_save_is_picked_up(web):
    """The journal says 'no answer' before the CRM is called, so a crash looks like a lost answer."""
    from callagent import desk
    s = state(web, "mill")
    task = change(s, "task")
    ws = web.headers["x-workspace"]
    with desk.connect() as c:
        c.execute("UPDATE changes SET state='unknown', who='Agent', key=? WHERE ws=? AND id=?",
                  ("mill:task:2027-01-18:line2", ws, task["id"]))
    s = web.post("/api/save", json={"call_id": "mill"}).json()
    assert len(s["tasks"]) == 2 and change(s, "task")["note"] == ""
