import pytest
from fastapi.testclient import TestClient

from harnessmerge import api

KEY = "room00000001"
client = TestClient(api.app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(api, "hall", api.Hall())


def sit(seat, key=KEY):
    return client.websocket_connect(f"/ws/{key}?client={seat}000001&seat={seat}")


def until(ws, want):
    for _ in range(20):
        m = ws.receive_json()
        if want(m):
            return m
    raise AssertionError("message never came")


def state(ws, rev):
    return until(ws, lambda m: m["type"] == "state" and m["rev"] == rev)


def edits(first, *ops):
    return {"type": "edits", "epoch": first["epoch"], "ops": [{"kind": "set", **o} for o in ops]}


def thin(oid="thin-w3"):
    return {"id": oid, "base": 1, "target": "wire", "key": "W3", "field": "awg", "value": 18}


HUNGRY = {"id": "lidar-110", "base": 1, "target": "node", "key": "LID", "field": "power", "value": 110}


def break_it():
    """Harness drops off, both sides edit, harness comes back. Returns the merged state."""
    with sit("harness") as h:
        first = state(h, 1)
    with sit("payload") as p:
        state(p, 1)
        p.send_json(edits(first, HUNGRY))
        assert state(p, 2)["solved"]["findings"] == []
        with sit("harness") as h:
            state(h, 2)
            h.send_json(edits(first, thin()))
            state(h, 3)
            ack = until(h, lambda m: m["type"] == "ack")
            assert ack["results"] == {"thin-w3": "applied"}
            return state(p, 3)


def test_offline_edit_merges_and_the_other_seat_sees_what_broke():
    merged = break_it()
    assert merged["report"]["status"] == "clash"
    assert [f["key"] for f in merged["solved"]["findings"]] == ["low_voltage:LID"]


def test_an_edit_resent_after_a_lost_reply_lands_once():
    with sit("harness") as h:
        first = state(h, 1)
        h.send_json(edits(first, thin()))
        state(h, 2)
    with sit("harness") as h:
        state(h, 2)
        h.send_json(edits(first, thin()))
        assert until(h, lambda m: m["type"] == "ack")["results"] == {"thin-w3": "applied"}
    assert client.get(f"/api/rooms/{KEY}").json()["rev"] == 2


def test_edits_queued_before_a_reset_do_not_reach_the_new_drawing():
    with sit("harness") as h:
        first = state(h, 1)
        client.post(f"/api/rooms/{KEY}/reset")
        h.send_json(edits(first, thin()))
        assert "reset" in until(h, lambda m: m["type"] == "error")["text"]
    assert client.get(f"/api/rooms/{KEY}").json()["rev"] == 1


def test_block_fix_release():
    s = break_it()
    at = {"rev": s["rev"], "epoch": s["epoch"]}
    url = f"/api/rooms/{KEY}"
    assert client.post(f"{url}/release", json={**at, "seat": "payload"}).status_code == 409
    assert client.get(f"{url}/wire-list.csv").status_code == 409
    assert client.post(f"{url}/fix", json={**at, "leave": "W77"}).status_code == 422
    kept = client.post(f"{url}/fix", json={**at, "leave": "w3"}).json()
    assert kept["source"] == "rules" and all("W3 to" not in o["title"] for o in kept["options"])
    pick = {**at, "seat": "payload", "client": "payload000001", "option": kept["options"][0]["id"]}
    assert client.post(f"{url}/apply", json=pick).json()["rev"] == 4
    assert client.post(f"{url}/apply", json=pick).status_code == 409
    assert client.post(f"{url}/release", json={**at, "rev": 4, "seat": "payload"}).status_code == 200
    csv = client.get(f"{url}/wire-list.csv").text.splitlines()
    assert len(csv) == 8 and any(",LIDAR,16,7.5,7.5,mast," in line for line in csv)


def test_rooms_are_separate_and_the_idle_one_makes_way(monkeypatch):
    monkeypatch.setattr(api, "MAX_ROOMS", 1)
    with sit("harness") as h:
        state(h, 1)
        with sit("payload", "room00000002") as p:
            assert p.receive()["code"] == 4429
    with sit("payload", "room00000002") as p:
        state(p, 1)
    assert client.get(f"/api/rooms/{KEY}").status_code == 404


def test_garbage_does_not_take_the_seat_down():
    with sit("harness") as h:
        first = state(h, 1)
        h.send_json({"type": "edits", "epoch": first["epoch"], "ops": "x"})
        until(h, lambda m: m["type"] == "error")
        h.send_json({"type": "edits", "epoch": first["epoch"], "ops": [{"id": "bad-op-1", "base": 1, "kind": ["x"]}]})
        assert until(h, lambda m: m["type"] == "ack")["results"]["bad-op-1"].startswith("refused")
        h.send_json({"type": "resolve", "epoch": first["epoch"], "held": 3})
        until(h, lambda m: m["type"] == "error")


def test_a_message_that_is_not_json_frees_the_seat():
    with sit("harness") as h:
        state(h, 1)
        h.send_text("not json")
    assert api.hall.seats[KEY] == []
