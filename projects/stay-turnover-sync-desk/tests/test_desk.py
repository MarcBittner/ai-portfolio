from fastapi.testclient import TestClient

from staydesk import engine, sample
from staydesk.api import app

client = TestClient(app)


def desk(added=(), approved=()):
    return client.post("/api/desk", json={"added": list(added), "approved": list(approved)})


def event(**over):
    return {"event_id": "u1", "channel": "Direct", "ref": "U-1", "version": 1, "kind": "booked", "home": "mesa", "arrive": 20, "depart": 22, "guests": 2, **over}


def test_repeat_and_late_older_messages_change_nothing():
    books, log = engine.ingest(sample.EVENTS)
    assert [row["outcome"].split(":")[0] for row in log].count("ignored") == 2
    assert books["D-301"]["arrive"] == 11
    assert "A-103" not in books


def test_sample_finds_the_double_booking_and_approving_clears_everything():
    first = desk().json()
    assert {i["kind"] for i in first["issues"]} == {"Double booking", "Turnover too short"}
    approved = []
    body = first
    while body["issues"]:
        approved.append(body["issues"][0]["id"])
        body = desk(approved=approved).json()
    assert body["clear"] and all(a["ran"] for a in body["audit"])
    assert body["spent"] == sum(a["cost"] for a in body["audit"]) > 0
    for home in body["homes"]:
        stays = home["bookings"]
        assert all(a["depart"] <= b["arrive"] for a, b in zip(stays, stays[1:], strict=False))


def test_an_approval_does_not_run_once_the_booking_has_changed():
    double = next(i for i in desk().json()["issues"] if i["kind"] == "Double booking")
    change = event(event_id="u2", channel="Channel B", ref="B-201", version=2, kind="changed", home="cedar", arrive=5, depart=8, guests=3)
    body = desk([change], [double["id"]]).json()
    assert body["audit"][0]["ran"] is False and body["spent"] == 0
    assert any(i["kind"] == "Double booking" for i in body["issues"])


def test_a_new_booking_on_taken_nights_gets_a_priced_move():
    body = desk([event(home="mesa", arrive=6, depart=8)]).json()
    mine = next(i for i in body["issues"] if i["ref"] == "U-1")
    assert mine["kind"] == "Double booking" and mine["fix"]["cost"] >= 0 and "Move U-1" in mine["fix"]["text"]


def test_wrong_input_names_the_field():
    for over, field in [({"depart": 20}, "depart"), ({"guests": 9}, "guests"), ({"home": "x"}, "home"), ({"arrive_time": "25:00"}, "arrive_time"), ({"ref": "A-100"}, "ref")]:
        response = desk([event(**over)])
        assert response.status_code == 422 and response.json()["detail"].startswith(field), response.json()
