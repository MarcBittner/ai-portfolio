import threading

from conftest import journal_count, legs

START = "2026-12-22T10:00"


def _book(client, service="full_groom"):
    r = client.post("/api/bookings", json={"client_id": 3, "service": service, "start": START})
    assert r.status_code == 201
    return r.json()


def test_overview_lists_clients_and_services(client):
    o = client.get("/api/overview").json()
    assert len(o["clients"]) == 30 and len(o["services"]) == 5
    assert o["policy"]["deposit_pct"] == 25
    assert {s["key"]: s["deposit_cents"] for s in o["services"]}["full_groom"] == 2250


def test_booking_sets_a_25_percent_deposit_due(client):
    a = _book(client)
    assert a["status"] == "booked" and a["deposit_cents"] == 2250 and a["price_cents"] == 9000


def test_pay_changes_state_and_posts_one_entry(client, eng):
    a = _book(client)
    r = client.post(f"/api/appointments/{a['id']}/pay", headers={"Idempotency-Key": "k-1"})
    b = r.json()
    assert r.status_code == 200 and b["payment"]["status"] == "succeeded"
    assert b["appointment_status"] == "deposit_paid" and b["replayed"] is False
    assert legs(b["payment"]["processor_ref"], "charge") == 1


def test_double_tap_is_one_charge(client, eng):
    a = _book(client)
    before = journal_count()
    results = []

    def tap():
        results.append(eng.pay_deposit(a["id"], "same-key"))

    threads = [threading.Thread(target=tap) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert {code for code, _ in results} == {200}
    assert len({body["payment"]["id"] for _, body in results}) == 1
    assert sum(1 for _, body in results if not body["replayed"]) == 1
    assert eng.row("SELECT COUNT(*) n FROM payments WHERE appointment_id=?", a["id"])["n"] == 1
    assert journal_count() == before + 1


def test_new_key_after_paid_is_refused(client):
    a = _book(client)
    client.post(f"/api/appointments/{a['id']}/pay", headers={"Idempotency-Key": "k-a"})
    r = client.post(f"/api/appointments/{a['id']}/pay", headers={"Idempotency-Key": "k-b"})
    assert r.status_code == 409 and r.json()["error"] == "deposit_already_paid"
    assert r.json()["charges_for_appointment"] == 1


def test_key_reuse_for_another_appointment_is_422(client):
    a, b = _book(client), _book(client, "nail_trim")
    client.post(f"/api/appointments/{a['id']}/pay", headers={"Idempotency-Key": "k-x"})
    r = client.post(f"/api/appointments/{b['id']}/pay", headers={"Idempotency-Key": "k-x"})
    assert r.status_code == 422


def test_pay_requires_a_key(client):
    a = _book(client)
    assert client.post(f"/api/appointments/{a['id']}/pay").status_code == 400


def test_booking_validation(client):
    assert client.post("/api/bookings", json={"client_id": 999, "service": "full_groom",
                                              "start": START}).status_code == 404
    assert client.post("/api/bookings", json={"client_id": 1, "service": "nope", "start": START}).status_code == 422
    assert client.post("/api/bookings", json={"client_id": 1, "service": "nail_trim",
                                              "start": "2026-01-01T10:00"}).status_code == 422


def test_cancel_inside_window_keeps_the_deposit_as_fee(client, eng):
    r = client.post("/api/appointments/41/cancel").json()
    assert r["policy"]["inside_window"] and r["policy"]["hours_until_start"] < 24
    assert r["fee_cents"] > 0 and r["refund_cents"] == 0
    row = eng.row("SELECT * FROM journal WHERE leg='cancel_fee'")
    assert row and row["kind"] == "cancellation"
    assert eng.trial_balance()["balanced"]


def test_cancel_outside_window_refunds_and_statement_agrees(client, eng):
    r = client.post("/api/appointments/43/cancel").json()
    assert not r["policy"]["inside_window"] and r["refund_cents"] > 0 and r["fee_cents"] == 0
    rec = client.get("/api/reconcile").json()
    assert [g["processor_ref"] for g in rec["gaps"]] == [eng.row("SELECT processor_ref r FROM payments "
                                                                 "WHERE appointment_id=44")["r"]]


def test_cancel_unsettled_charge_is_refused(client):
    assert client.post("/api/appointments/44/cancel").status_code == 409


def test_cancel_unpaid_booking_moves_no_money(client):
    before = journal_count()
    r = client.post("/api/appointments/50/cancel").json()
    assert r["fee_cents"] == 0 and r["refund_cents"] == 0
    assert journal_count() == before


def test_complete_recognises_the_deposit(client, eng):
    a = _book(client)
    client.post(f"/api/appointments/{a['id']}/pay", headers={"Idempotency-Key": "k-c"})
    before = eng.balances(1)["pro_earnings"]
    assert client.post(f"/api/appointments/{a['id']}/complete").json()["status"] == "completed"
    assert eng.balances(1)["pro_earnings"] == before - 2250
