import threading

import pytest
from fastapi.testclient import TestClient

from boxsync import main

SID = "a" * 20


@pytest.fixture
def client():
    main.boxes.clear()
    c = TestClient(main.app)
    c.put(f"/api/box/{SID}", json={"journal": []})
    return c


def edit(op_id, base, value, **more):
    return {"type": "edit", "op_id": op_id, "device": "phone", "box": 1, "sku": "hand", "field": "qty",
            "base": base, "value": value, "price_seen": 795, **more}


def send(client, op, sid=SID):
    return client.post(f"/api/box/{sid}/ops", json=op)


def test_an_edit_is_answered_with_the_box(client):
    r = send(client, edit("op-1", 2, 3)).json()
    assert r["outcome"]["kind"] == "applied"
    assert r["view"]["state"]["lines"]["hand"]["qty"] == 3
    assert r["view"]["seq"] == 1


def test_after_a_restart_the_page_brings_the_journal_and_nothing_is_lost(client):
    before = send(client, edit("op-1", 2, 3)).json()["view"]
    main.boxes.clear()
    assert send(client, edit("op-2", 3, 4)).status_code == 404
    again = client.put(f"/api/box/{SID}", json={"journal": before["journal"]}).json()
    assert again["state"] == before["state"]
    assert send(client, edit("op-1", 2, 3)).json()["view"]["seq"] == 1
    assert send(client, edit("op-2", 3, 4)).json()["view"]["state"]["lines"]["hand"]["qty"] == 4


def test_a_second_journal_does_not_replace_a_box_that_is_there(client):
    send(client, edit("op-1", 2, 3))
    assert client.put(f"/api/box/{SID}", json={"journal": []}).json()["seq"] == 1


def test_visitors_do_not_share_a_box(client):
    other = "b" * 20
    client.put(f"/api/box/{other}", json={"journal": []})
    send(client, edit("op-1", 2, 3))
    assert client.get(f"/api/box/{other}").json()["state"]["lines"]["hand"]["qty"] == 2


def test_of_many_racing_edits_with_the_same_base_one_wins(client):
    kinds = []
    threads = [threading.Thread(target=lambda n=n: kinds.append(send(client, edit(f"op-{n}", 2, 3 + n)).json()["outcome"]["kind"]))
               for n in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(kinds) == ["applied"] + ["conflict"] * 11


@pytest.mark.parametrize("op", [
    edit("op-1", 2, -1), edit("op-1", 2, 21), edit("op-1", 2, 3, sku="nope"), edit("", 2, 3), edit("op-1", 2, True),
    edit("op-1", 2, 3, field="swap"), {"type": "price", "op_id": "x", "sku": "hand", "value": 0},
    {"type": "stock", "op_id": "x", "sku": "hand", "value": 10**9}, {"type": "what"}, []])
def test_bad_input_is_refused_in_words(client, op):
    r = send(client, op)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_limits(client, monkeypatch):
    assert client.get("/api/box/short").status_code == 404
    assert client.put("/api/box/short", json={"journal": []}).status_code == 422
    monkeypatch.setattr(main, "MAX_OPS", 1)
    send(client, edit("op-1", 2, 3))
    assert send(client, edit("op-1", 2, 3)).status_code == 200
    assert send(client, edit("op-2", 3, 4)).status_code == 422
    assert client.put(f"/api/box/{'c' * 20}", content=b"x" * (main.MAX_BODY + 1)).status_code == 413


def test_the_oldest_box_makes_room(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_BOXES", 2)
    for c in "xyz":
        client.put(f"/api/box/{c * 20}", json={"journal": []})
    assert client.get(f"/api/box/{SID}").status_code == 404
    assert client.get(f"/api/box/{'z' * 20}").status_code == 200


def test_many_long_boxes_make_room_too(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_OPS_IN_ALL", 3)
    other = "b" * 20
    client.put(f"/api/box/{other}", json={"journal": []})
    send(client, edit("op-1", 2, 3))
    for n in range(3):
        assert send(client, edit(f"op-{n}", 2 + n, 3 + n), other).status_code == 200
    assert client.get(f"/api/box/{SID}").status_code == 404
    assert client.get(f"/api/box/{other}").json()["seq"] == 3


def test_answers_of_the_server_are_not_kept_by_a_cache(client):
    for path in (f"/api/box/{SID}", "/api/box/unknown"):
        assert client.get(path).headers["cache-control"] == "private, no-store"


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
