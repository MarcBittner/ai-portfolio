import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from docketupdate import main
from docketupdate.sample import DOCKET, ORDERS
from docketupdate.store import Store

FIRST = ORDERS[0]["text"]
FRIDAY = "2027-06-11"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(main, "store", Store(tmp_path / "a.sqlite"))
    main.ai._calls.clear()
    return TestClient(main.app, raise_server_exceptions=False)


def new(client):
    return client.post("/api/workspaces", json={}).json()


def plan(client, w, **more):
    return client.post(f"/api/workspaces/{w['id']}/plan", json={"text": FIRST, **more}).json()


def approve(client, w, p, decisions, text=FIRST):
    return client.post(f"/api/workspaces/{w['id']}/approve", json={
        "text": text, "model_ops": p["model_ops"], "decisions": decisions, "version": p["version"], "fingerprint": p["fingerprint"]})


def dates(state):
    return {e["id"]: e["date"] for e in state["entries"]}


def settled(client, w, day=FRIDAY, **more):
    p = plan(client, w, **more)
    d = {h["id"]: day if h["kind"] == "weekday" else h["suggested"] for h in p["holds"]}
    p = plan(client, w, model_ops=p["model_ops"], decisions=d)
    d |= {h["id"]: day for h in p["holds"] if h["kind"] == "weekday"}
    return plan(client, w, model_ops=p["model_ops"], decisions=d), d


def test_the_whole_way(client):
    w = new(client)
    p = plan(client, w)
    assert p["label"] == "No model is connected" and not p["ready"]
    assert approve(client, w, p, {}).status_code == 409
    assert dates(client.get(f"/api/workspaces/{w['id']}").json()) == dates(w)

    p, d = settled(client, w)
    done = approve(client, w, p, d).json()
    got = dates(done)
    assert (got["trial"], got["close"], got["written"], got["expert"]) == ("2027-09-20", FRIDAY, "2027-05-12", "2027-01-19")
    assert done["history"][0]["title"] == "Order approved, 7 changes" and done["undo"]
    assert next(e for e in done["entries"] if e["id"] == "disclosures")["anchor"] == "trial"

    back = client.post(f"/api/workspaces/{w['id']}/undo", json={"version": done["version"]}).json()
    assert dates(back) == dates(w) and not back["undo"]


def test_pressing_approve_twice_writes_once(client):
    w = new(client)
    p, d = settled(client, w)
    assert [approve(client, w, p, d).status_code for _ in range(2)] == [200, 409]


def test_a_plan_made_before_someone_elses_change_is_not_written(client):
    w = new(client)
    p, d = settled(client, w)
    other = client.post(f"/api/workspaces/{w['id']}/deadlines/dispositive/done", json={"version": w["version"], "done": True})
    assert other.status_code == 200
    r = approve(client, w, p, d)
    assert r.status_code == 409 and "changed" in r.json()["detail"]
    assert dates(client.get(f"/api/workspaces/{w['id']}").json())["trial"] == "2027-05-17"
    # Same docket, but not the plan that was on the screen.
    fresh, d = settled(client, w)
    assert approve(client, w, fresh | {"fingerprint": "0"}, d).status_code == 409


def test_undo_closes_after_later_work(client):
    w = new(client)
    p, d = settled(client, w)
    s = approve(client, w, p, d).json()
    s = client.post(f"/api/workspaces/{w['id']}/deadlines/expert/done", json={"version": s["version"], "done": True}).json()
    assert s["undo"] is None
    assert client.post(f"/api/workspaces/{w['id']}/undo", json={"version": s["version"]}).status_code == 409


def test_visitors_do_not_see_each_other(client):
    a, b = new(client), new(client)
    p, d = settled(client, a)
    approve(client, a, p, d)
    assert dates(client.get(f"/api/workspaces/{b['id']}").json()) == dates(b)
    assert client.get("/api/workspaces/" + "0" * 32).status_code == 410
    assert client.get("/api/workspaces/1' or 1=1").status_code == 422


def test_restart_takes_the_browsers_copy_back(client, tmp_path, monkeypatch):
    w = new(client)
    p, d = settled(client, w)
    copy = approve(client, w, p, d).json()
    monkeypatch.setattr(main, "store", Store(tmp_path / "a.sqlite"))
    assert client.get(f"/api/workspaces/{w['id']}").status_code == 410
    back = client.post("/api/workspaces", json={"copy": copy}).json()
    assert back == copy
    # A second tab that hands in an older copy gets the one already there.
    assert client.post("/api/workspaces", json={"copy": w}).json() == copy
    assert dates(client.post(f"/api/workspaces/{w['id']}/undo", json={"version": back["version"]}).json()) == dates(w)


def test_a_broken_copy_is_refused(client):
    w = new(client)
    loop = [e | {"anchor": "offer"} if e["id"] == "offer" else e for e in w["entries"]]
    for bad in (w | {"entries": loop}, w | {"entries": w["entries"] * 2}, w | {"today": "x"}, w | {"version": 0},
                w | {"entries": [e | {"anchor": "gone"} if e["kind"] == "rule" else e for e in w["entries"]]}):
        assert client.post("/api/workspaces", json={"copy": bad | {"id": "f" * 32}}).status_code == 422


def test_own_deadlines_are_counted_and_move_with_their_anchor(client):
    w = new(client)
    url = f"/api/workspaces/{w['id']}/deadlines"
    s = client.post(url, json={"version": 1, "name": "Exhibit list", "kind": "rule", "anchor": "trial", "days": 14, "direction": "before"}).json()
    s = client.post(url, json={"version": s["version"], "name": "Answers to requests for admission", "kind": "service", "trigger": "2026-12-18",
                               "days": 30, "mail": True}).json()
    got = {e["name"]: e["date"] for e in s["entries"]}
    assert got["Exhibit list"] == "2027-05-03" and got["Answers to requests for admission"] == "2027-01-22"
    p = plan(client, s)
    # Fourteen days before Sep 20 is Labor Day.
    assert next(r for r in p["rows"] if r["name"] == "Exhibit list")["after"] == "2027-09-03"
    assert client.post(f"{url}/trial/remove", json={"version": s["version"]}).status_code == 409
    assert client.post(url, json={"version": s["version"], "name": "exhibit list", "kind": "order", "date": "2027-05-01"}).status_code == 422
    assert client.post(url, json={"version": s["version"], "name": "No date", "kind": "order"}).status_code == 422


@pytest.mark.parametrize("body", [{"text": ""}, {"text": "x" * 12001}, {"text": "June 1, 2027 " * 90}, {}, {"text": "x", "reader": "wrong"}])
def test_bad_input_gets_a_plain_answer(client, body):
    w = new(client)
    r = client.post(f"/api/workspaces/{w['id']}/plan", json=body)
    assert r.status_code == 422


def test_too_long_a_body(client):
    assert client.post("/api/workspaces", content=b"x" * 500_000).status_code == 413


def test_planted_wrong_reading(client):
    w = new(client)
    p = plan(client, w, reader="wrong")
    assert p["label"] == "Planted wrong reading" and len(p["refused"]) == 3
    p, d = settled(client, w, reader="wrong")
    assert p["ready"]
    got = dates(approve(client, w, p, d).json())
    assert (got["expert"], got["close"], got["dispositive"]) == ("2027-01-19", FRIDAY, "2027-04-02")


@pytest.fixture
def gateway(monkeypatch):
    box = {"status": 200, "content": "", "seen": None, "extra": {}}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            box["seen"] = json.loads(self.rfile.read(int(self.headers["content-length"])))
            box["path"] = self.path
            out = json.dumps({"model": "test-model", "choices": [{"message": {"content": box["content"]}}]} | box["extra"]).encode()
            self.send_response(box["status"])
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    box["url"] = f"http://127.0.0.1:{s.server_port}"
    yield box
    s.shutdown()


def test_model_reading_is_used_and_checked(client, gateway, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", gateway["url"])
    gateway["content"] = "```json\n" + json.dumps({"changes": [
        {"action": "set", "key": "trial", "date": "2027-09-20", "quote": "Jury trial, currently set for May 17, 2027, is continued to September 20, 2027"},
        {"action": "set", "key": "expert", "date": "2027-05-24", "quote": "All other deadlines in the Scheduling Order"}]}) + "\n```"
    p = plan(client, new(client))
    assert p["label"] == "test-model" and gateway["path"] == "/v1/chat/completions"
    assert [r["claim"] for r in p["refused"]] == ["Expert disclosures to Mon, May 24, 2027"]
    rows = {r["id"]: r for r in p["rows"]}
    assert rows["trial"]["after"] == "2027-09-20" and rows["expert"]["after"] == "2027-01-19"
    assert sorted(h["kind"] for h in p["holds"]) == ["missed", "weekday"]


@pytest.mark.parametrize("bad", ["offline", "500", "prose", "list", "dead", "nonsense"])
def test_without_a_usable_answer_the_rules_read_the_order(client, gateway, monkeypatch, bad):
    monkeypatch.setenv("LLM_GATEWAY_URL", {"dead": "http://127.0.0.1:9", "nonsense": "::not an address"}.get(bad, gateway["url"]))
    gateway["content"] = {"prose": "Sure! The trial moved.", "list": '{"changes": 5}'}.get(bad, '{"changes": []}')
    gateway["status"] = 500 if bad == "500" else 200
    gateway["extra"] = {"x_tier": "offline"} if bad == "offline" else {}
    p = plan(client, new(client))
    assert p["model_ops"] is None and "model" in p["label"].lower()
    assert {r["id"]: r["after"] for r in p["rows"]}["trial"] == "2027-09-20"


def test_sample_reset_and_health(client):
    w = new(client)
    s = client.post(f"/api/workspaces/{w['id']}/deadlines/trial/done", json={"version": 1, "done": True}).json()
    s = client.post(f"/api/workspaces/{w['id']}/reset", json={"version": s["version"]}).json()
    assert dates(s) == {e["id"]: e["date"] for e in DOCKET}
    assert client.get("/health").status_code == 200
    assert client.get("/api/start").headers["cache-control"] == "private, no-store"
