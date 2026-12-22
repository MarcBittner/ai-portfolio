import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient

from prodesk import db, stripe_sim
from prodesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()


def home():
    return client.get("/api/home").json()


def appt(pet, when="today"):
    day = date.today() + timedelta(days=0 if when == "today" else 1)
    return next(a for a in home()["appointments"] if a["pet"] == pet and a["starts"].startswith(day.isoformat()))


def charge(a, **body):
    return client.post(f"/api/appointments/{a['id']}/charge", json=body).json()


def test_two_taps_charge_once_and_a_replayed_webhook_moves_nothing():
    a = appt("Juno")
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda _: charge(a), range(4)))
    assert sum(not r["duplicate"] for r in got) == 1
    before = home()["money"]
    out = client.post(f"/api/payments/{got[0]['payment']['id']}/redeliver").json()
    assert out == {"applied": False, "deliveries": 2, "unchanged": True}
    assert home()["money"] == before and before["balanced"]


def test_unsigned_webhook_is_refused():
    body = json.dumps({"id": "evt_x", "payment": 1})
    assert client.post("/api/stripe/webhook", content=body, headers={"stripe-signature": "t=1,v1=00"}).status_code == 400
    ok = client.post("/api/stripe/webhook", content=body, headers={"stripe-signature": stripe_sim.sign(body)})
    assert ok.json()["applied"] is False


def test_risky_card_is_held_until_released_and_a_tested_card_is_blocked():
    start = home()["money"]["you"]
    blocked = charge(appt("Tank"), card="testing")["payment"]
    assert blocked["status"] == "blocked" and home()["money"]["you"] == start
    held = charge(appt("Juno"), card="new_zip")["payment"]
    assert held["status"] == "held" and home()["money"]["held"] > 0
    assert client.post(f"/api/payments/{held['id']}/release").status_code == 200
    money = home()["money"]
    assert money["held"] == 0 and money["you"] > start and money["balanced"]


def test_refunding_a_held_payment_returns_every_leg():
    start = home()["money"]
    held = charge(appt("Juno"), card="new_zip")["payment"]
    client.post(f"/api/payments/{held['id']}/refund")
    assert home()["money"] == start


def test_an_advance_is_repaid_from_later_sales():
    offer = client.get("/api/advance").json()
    assert offer["offer"] > 0
    assert client.get("/api/advance?extra_disputes=5").json()["offer"] == 0
    assert client.post("/api/advance/accept").status_code == 200
    assert client.post("/api/advance/accept").status_code == 409
    paid = charge(appt("Juno"))["payment"]
    assert home()["money"]["advance"] == paid["cents"] * 12 // 100


def slots(day, service=1, client_id=4):
    return client.get(f"/api/slots?service_id={service}&day={day}&client_id={client_id}").json()


def test_repeat_booking_moves_around_a_clash_and_the_database_refuses_overlap():
    day = date.today() + timedelta(days=16)
    first = slots(day)[0]
    with db.connect() as c:
        c.execute("INSERT INTO appointment (client_id, service_id, staff_id, resource_id, starts, ends, cents) "
                  "VALUES (2, 1, 1, 1, %s, %s, 1)", (db.at(day + timedelta(weeks=2), 9), db.at(day + timedelta(weeks=2), 11)))
    out = client.post("/api/appointments", json={"client_id": 4, "service_id": 1, "starts": first["starts"],
                                                 "every_weeks": 2, "times": 3}).json()
    assert [r["state"] for r in out["results"]] == ["booked", "moved", "booked"]
    assert client.get(f"/api/series/{out['series']}.ics").text.count("BEGIN:VEVENT") == 3
    again = client.post("/api/appointments", json={"client_id": 2, "service_id": 1, "starts": first["starts"]})
    assert again.status_code == 409
    with pytest.raises(psycopg.errors.ExclusionViolation), db.connect() as c:
        c.execute("INSERT INTO appointment (client_id, service_id, staff_id, resource_id, starts, ends, cents) "
                  "VALUES (2, 1, 1, 2, %s, %s, 1)", (db.at(day, 9), db.at(day, 10)))


def test_only_the_qualified_groomer_takes_a_full_groom():
    assert {s["staff"] for s in slots(date.today() + timedelta(days=20))} == {"Jo"}


def test_move_request_reschedules_and_replies_once():
    before = appt("Biscuit", "tomorrow")
    thread = next(t for t in client.get("/api/threads").json() if t["client"]["pet"] == "Biscuit")
    p = thread["proposal"]
    assert p["action"]["kind"] == "move" and p["action"]["starts"] > before["starts"]
    assert client.post("/api/threads/1/reply", json={"body": p["draft"]}).status_code == 200
    moved = next(a for a in home()["appointments"] if a["id"] == before["id"])
    assert moved["starts"] == p["action"]["starts"]
    assert client.post("/api/threads/1/reply", json={"body": "again"}).status_code == 409


def test_cancel_offers_the_time_to_the_waiting_list():
    assert client.post(f"/api/appointments/{appt('Biscuit', 'tomorrow')['id']}/cancel").json()["offered_to"] == "Elena Ruiz"


def test_automations_send_once_and_only_when_on():
    assert client.post("/api/automations/winback/run").status_code == 409
    assert client.post("/api/automations/remind/run").json()["sent"] == 2
    assert client.post("/api/automations/remind/run").json()["sent"] == 0
    client.post("/api/automations/winback", json={"enabled": True})
    assert client.post("/api/automations/winback/run").json()["sent"] == 1
