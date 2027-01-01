import json
import threading

import pytest
from fastapi.testclient import TestClient
from test_desk import NEW

from asklaunch import store
from asklaunch.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(app) as c:
        yield c


def step(client, desk, seq, **event):
    return client.post(f"/api/desks/{desk}/steps", json={"seq": seq, "event": event})


def test_a_second_window_cannot_overwrite_the_first(client):
    d = client.post("/api/desks", json={}).json()
    assert step(client, d["id"], 0, kind="answer", question="rest", option="review").status_code == 200
    late = step(client, d["id"], 0, kind="answer", question="rest", option="refuse")
    assert late.status_code == 409 and late.json()["stale"]
    now = client.get(f"/api/desks/{d['id']}").json()
    assert now["seq"] == 1 and now["desk"]["answered"][0]["label"] == "Review by hand"


def test_visitors_have_their_own_desk(client):
    a, b = (client.post("/api/desks", json={}).json() for _ in "ab")
    step(client, a["id"], 0, kind="take_past")
    assert client.get(f"/api/desks/{b['id']}").json()["desk"]["hand"] == 109


def test_after_a_restart_the_browser_brings_the_desk_back(client):
    d = client.post("/api/desks", json={}).json()
    kept = step(client, d["id"], 0, kind="take_past").json()
    store.start()
    assert client.get(f"/api/desks/{d['id']}").status_code == 404
    assert step(client, d["id"], 1, kind="launch").status_code == 404
    back = client.post("/api/desks", json={"id": d["id"], "events": kept["events"]}).json()
    assert back == kept
    assert step(client, d["id"], 1, kind="launch").status_code == 200
    # A second window with an older copy gets the newer desk, it does not replace it.
    assert client.post("/api/desks", json={"id": d["id"], "events": []}).json()["seq"] == 2


def test_the_same_request_from_many_callers_at_once_is_stored_once(client):
    d = client.post("/api/desks", json={}).json()["id"]
    assert client.post(f"/api/desks/{d}/requests", json=NEW).status_code == 409
    step(client, d, 0, kind="take_past")
    step(client, d, 1, kind="launch")
    found = []

    def send():
        found.append(client.post(f"/api/desks/{d}/requests", json=NEW))

    threads = [threading.Thread(target=send) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert {r.status_code for r in found} == {200}
    assert {r.json()["decision"] for r in found} == {"approve"}
    assert client.get(f"/api/desks/{d}").json()["seq"] == 3


def test_wrong_input_gets_a_plain_message(client):
    d = client.post("/api/desks", json={}).json()["id"]
    for answer, code in ((step(client, d, 0, kind="ask", text=""), 422), (step(client, d, 0, kind="ask", text="Hi."), 422),
                         (step(client, d, 0, kind="ask", text="x" * 3000), 422), (step(client, d, 0), 422),
                         (step(client, d, 0, kind="past", csv="\x00"), 422),
                         (step(client, d, 0, kind="past", csv="x" * 1_000_001), 413),
                         (client.post("/api/desks", content="{"), 422), (client.get("/api/desks/none"), 404),
                         (client.post(f"/api/desks/{d}/requests", json={}), 409),
                         (client.post("/api/desks", json={"events": [{"kind": "launch"}] * 2}), 409)):
        assert answer.status_code == code and answer.json()["error"]
    assert client.get("/health").json() == {"status": "ok", "model": "none"}


def test_reset_forgets(client):
    d = client.post("/api/desks", json={}).json()["id"]
    client.delete(f"/api/desks/{d}")
    assert client.get(f"/api/desks/{d}").status_code == 404


def test_odd_values_get_a_plain_message_and_leave_the_desk_usable(client):
    d = client.post("/api/desks", json={}).json()["id"]
    for event in ({"kind": "ask", "text": "Small credits \ud800 go through."}, {"kind": "launch", "more": float("nan")},
                  {"kind": "add_rule", "field": "item", "value": "software", "outcome": ["approve"]}):
        r = client.post(f"/api/desks/{d}/steps", content=json.dumps({"seq": 0, "event": event}),
                        headers={"content-type": "application/json"})
        assert r.status_code == 422 and r.json()["error"]
    assert client.get(f"/api/desks/{d}").json()["seq"] == 0


def test_a_desk_stays_small_enough_for_the_browser_to_bring_it_back(client):
    now = client.post("/api/desks", json={}).json()
    text = now["desk"]["csv"] + "\n" * 200_000
    for seq in range(6):
        r = step(client, now["id"], seq, kind="past", csv=text)
        if r.status_code != 200:
            break
        now = r.json()
    assert r.status_code == 409 and "too much" in r.json()["error"]
    store.start()
    assert client.post("/api/desks", json={"id": now["id"], "events": now["events"]}).json() == now
