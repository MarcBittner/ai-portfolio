import pytest
from fastapi.testclient import TestClient

from plg import ledger as lg
from plg import nacha
from plg.api import app

E = lg.sample_entries()
GOOD = nacha.build_file(E)


def test_check_digit_known_routing():
    assert nacha.check_digit_ok("091000019")
    assert not nacha.check_digit_ok("091000010")


def test_roundtrip_parses_clean():
    entries, issues = nacha.parse(GOOD)
    assert issues == [] and [e.amount_cents for e in entries] == [184250, 231000, 99875]


def test_every_record_is_94_wide():
    assert {len(x) for x in GOOD.split("\n") if x} == {94}


def test_tampered_amount_caught_by_control_total():
    lines = GOOD.split("\n")
    lines[2] = lines[2][:29] + "0000184251" + lines[2][39:]
    codes = {i.code for i in nacha.parse("\n".join(lines))[1]}
    assert "CREDIT_TOTAL" in codes


def test_bad_routing_flagged_with_line():
    lines = GOOD.split("\n")
    lines[3] = lines[3][:3] + "091000010" + lines[3][12:]
    issues = nacha.parse("\n".join(lines))[1]
    assert any(i.code == "ROUTING_CHECK_DIGIT" and i.line == 4 for i in issues)


def test_short_record_flagged():
    assert any(i.code == "RECORD_LENGTH" for i in nacha.parse(GOOD.replace("\n", " \n", 1))[1])


def test_debit_code_rejected():
    lines = GOOD.split("\n")
    lines[2] = "627" + lines[2][3:]
    assert any(i.code == "TRANSACTION_CODE" for i in nacha.parse("\n".join(lines))[1])


def test_submit_posts_balanced_legs():
    led = lg.Ledger()
    led.submit(GOOD, "k1")
    assert led.balances() == {"employer_funding": -515125, "in_transit": 515125}
    assert all(c["ok"] for c in led.check_invariants())


def test_same_key_same_file_is_replay_not_duplicate():
    led = lg.Ledger()
    a = led.submit(GOOD, "k1")
    b = led.submit(GOOD, "k1")
    assert b.replayed and b.batch_id == a.batch_id and len(led.payments()) == 3 and len(led.journal()) == 6


def test_same_key_other_file_conflicts():
    led = lg.Ledger()
    led.submit(GOOD, "k1")
    with pytest.raises(lg.Conflict):
        led.submit(nacha.build_file(E[:2]), "k1")


def test_rejected_batch_leaves_no_trace():
    led = lg.Ledger()
    with pytest.raises(lg.Rejected):
        led.submit(GOOD.replace("0000184250", "0000184251"), "k2")
    assert led.payments() == [] and led.journal() == []


def test_settle_then_return_reverses_to_zero():
    led = lg.Ledger()
    led.submit(GOOD, "k1")
    led.settle(1)
    assert led.balances()["employee_paid"] == 184250
    led.return_payment(1, "R01")
    assert led.balances().get("employee_paid", 0) == 0
    assert all(c["ok"] for c in led.check_invariants())


def test_return_before_settlement_comes_from_in_transit():
    led = lg.Ledger()
    led.submit(GOOD, "k1")
    led.return_payment(2, "R03")
    assert led.balances()["in_transit"] == 515125 - 231000
    assert all(c["ok"] for c in led.check_invariants())


def test_illegal_transitions():
    led = lg.Ledger()
    led.submit(GOOD, "k1")
    led.settle(1)
    with pytest.raises(lg.IllegalTransition):
        led.settle(1)
    led.return_payment(1, "R02")
    with pytest.raises(lg.IllegalTransition):
        led.return_payment(1, "R02")


def test_unknown_return_code_and_payment():
    led = lg.Ledger()
    led.submit(GOOD, "k1")
    with pytest.raises(ValueError):
        led.return_payment(1, "R99")
    with pytest.raises(KeyError):
        led.settle(99)


@pytest.mark.parametrize("kind", ["drop_leg", "edit_amount", "silent_status"])
def test_invariants_fail_on_each_corruption(kind):
    led = lg.Ledger()
    led.submit(GOOD, "k1")
    assert not all(c["ok"] for c in lg.corrupted_copy(led, kind))
    assert all(c["ok"] for c in led.check_invariants())


def test_api_flow():
    c = TestClient(app)
    c.post("/api/reset")
    f = c.get("/api/sample").json()["file"]
    r = c.post("/api/batches", json={"file": f}, headers={"Idempotency-Key": "a"})
    assert r.status_code == 201
    assert c.post("/api/batches", json={"file": f}, headers={"Idempotency-Key": "a"}).status_code == 200
    bad = c.get("/api/sample?kind=tampered_total").json()["file"]
    r = c.post("/api/batches", json={"file": bad}, headers={"Idempotency-Key": "b"})
    assert r.status_code == 422 and r.json()["rejected"][0]["code"] == "CREDIT_TOTAL"
    assert c.post("/api/payments/1/settle").status_code == 200
    assert c.post("/api/payments/1/settle").status_code == 409
    assert c.post("/api/payments/1/return", json={"code": "R01"}).status_code == 200
    assert all(x["ok"] for x in c.get("/api/invariants").json()["checks"])
    assert not all(x["ok"] for x in c.get("/api/invariants?corrupt=drop_leg").json()["checks"])
    assert c.get("/health").status_code == 200
