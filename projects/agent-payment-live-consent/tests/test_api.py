"""The running service: the stream, the person's screen, the store and the record."""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from liveyes import api, live
from liveyes.data import conversations

A, B = "a" * 32, "b" * 32


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LIVEYES_GATEWAY_URL", raising=False)
    monkeypatch.setattr(live, "SPEED", 50)
    api.store.clear()


@pytest.fixture
def client():
    with TestClient(api.app) as c:
        yield c


def run(client, request, visitor=A):
    r = client.post("/api/live", json={"request": request}, headers={"x-visitor": visitor})
    assert r.status_code == 200
    return [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")]


@pytest.mark.parametrize("request_id,verdict", [("train", "approved"), ("sofa", "refused"), ("roof", "held"),
                                                ("club", "refused"), ("flowers", "refused"), ("stay", "held")])
def test_each_request(client, request_id, verdict):
    assert run(client, request_id)[-1]["verdict"] == verdict


def test_a_pressured_person_sees_only_the_ordinary_waiting_text(client):
    pressured, silent = run(client, "roof"), run(client, "stay")
    waiting = pressured[0]["person_screen"]
    assert pressured[-1]["person_screen"] == silent[-1]["person_screen"] == waiting
    for word in ("pressure", "safe", "danger", "held", "beside"):
        assert word not in waiting.lower()


def test_only_an_approved_session_gets_a_signed_yes(client):
    tries = run(client, "train")[-1]["yes_tries"]
    assert [t["result"] == "accepted" for t in tries] == [True, False, False, False, False]
    assert run(client, "roof")[-1]["yes_tries"] == []


def test_typed_text_and_salt_are_gone_and_the_record_still_checks(client):
    for c in conversations()["requests"]:
        end = run(client, c["id"])[-1]
        assert end["record"]["included"] and end["record"]["grows_only"]
        stored = api.store.path.read_bytes()
        for line in c["typed"]:
            if len(line) > 5:
                assert line.encode() not in stored
    assert api.store.typed_rows() == 0


def test_a_visitor_who_leaves_half_way_leaves_no_typed_text(client):
    async def leave():
        gen = live.run_session(api.store, api.desk, A, conversations()["requests"][2])
        await anext(gen)
        assert api.store.typed_rows() == 1
        await gen.aclose()

    asyncio.run(leave())
    assert api.store.typed_rows() == 0


def test_two_visitors_do_not_see_each_other(client):
    run(client, "train", A)
    mine = client.get("/api/record", headers={"x-visitor": A}).json()["lines"]
    theirs = client.get("/api/record", headers={"x-visitor": B}).json()["lines"]
    assert len(mine) == len(theirs) + 1


def test_changing_an_old_line_in_a_copy_shows(client):
    run(client, "train")
    old = client.post("/api/tamper", json={"line": 2, "amount": "9999.00"}, headers={"x-visitor": A}).json()
    assert old["included"] is False and old["grows_only"] is False
    newest = client.post("/api/tamper", json={"line": 4, "amount": "9999.00"}, headers={"x-visitor": A})
    assert newest.status_code == 422  # only old lines: the ones under the saved head
    assert client.get("/api/record", headers={"x-visitor": A}).json()["lines"][1]["amount"] != "9999.00"


def test_the_same_amount_is_not_a_change(client):
    line = client.get("/api/record", headers={"x-visitor": A}).json()["lines"][0]
    r = client.post("/api/tamper", json={"line": 1, "amount": line["amount"]}, headers={"x-visitor": A})
    assert r.status_code == 409


def test_reset_brings_back_the_first_visit(client):
    first = client.get("/api/record", headers={"x-visitor": A}).json()
    run(client, "train")
    assert client.post("/api/reset", headers={"x-visitor": A}).json() == first


@pytest.mark.parametrize("body", [{"request": "nope"}, {"request": "x" * 500}, {}])
def test_bad_input_is_refused(client, body):
    assert client.post("/api/live", json=body, headers={"x-visitor": A}).status_code in (413, 422)


def test_bad_visitor_and_oversize(client):
    assert client.get("/api/record", headers={"x-visitor": "<script>"}).status_code == 422
    big = client.post("/api/tamper", content=b"x" * 10000, headers={"x-visitor": A})
    assert big.status_code == 413


def test_a_full_door_turns_away(client, monkeypatch):
    monkeypatch.setattr(api, "door", live.door(places=0))
    r = client.post("/api/live", json={"request": "train"}, headers={"x-visitor": A})
    assert r.status_code == 429 and r.headers["retry-after"]


def test_health_page_and_load(client):
    assert client.get("/health").status_code == 200
    assert "Run the five checks" in client.get("/").text
    assert client.post("/api/load", json={"level": 1000}).json()["arrived"] > 1000
    assert client.post("/api/load", json={"level": 7}).status_code == 422


@pytest.mark.parametrize("sessions", [0, 1, 2, 5])
def test_an_edit_to_any_old_line_fails_both_proofs_at_every_record_size(client, sessions):
    """A saved size that is a power of two is the trap: the older head then enters the proof by itself."""
    for _ in range(sessions):
        run(client, "flowers")
    for number in range(1, 3 + sessions):
        t = client.post("/api/tamper", json={"line": number, "amount": "1.00"}, headers={"x-visitor": A}).json()
        assert (t["included"], t["grows_only"]) == (False, False), t
