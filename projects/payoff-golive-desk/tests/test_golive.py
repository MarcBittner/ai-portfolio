import itertools

from fastapi.testclient import TestClient

from golive import checks, engine
from golive.api import app

client = TestClient(app)
ON = {k: True for k in engine.OPTIONS}
FIXED = {k: True for k in engine.HANDLING}
OFF = {k: False for k in engine.OPTIONS}
BROKEN = {k: False for k in engine.HANDLING}


def fails(config, handling):
    return {r["name"] for r in checks.run(config, handling)["results"] if not r["ok"]}


def test_untouched_integration_is_blocked_and_fixed_one_is_ready():
    before = client.post("/api/run", json={}).json()
    assert not before["check"]["ready"] and before["rejected"]
    after = client.post("/api/run", json={"config": ON, "handling": FIXED}).json()
    assert after["check"]["ready"]
    assert all(row["ok"] for row in after["ledger"])


def test_ready_only_with_every_option_and_every_fix():
    for bits in itertools.product([False, True], repeat=8):
        config = dict(zip(engine.OPTIONS, bits[:4], strict=True))
        handling = dict(zip(engine.HANDLING, bits[4:], strict=True))
        assert checks.run(config, handling)["ready"] == all(bits), (config, handling)


def test_each_missing_fix_fails_its_own_check():
    names = {
        "idempotency_key": "A retry after a timeout makes one payment",
        "dedupe_events": "A repeated webhook changes nothing",
        "forward_only": "A late webhook cannot move a payment backwards",
        "handle_returns": "A returned payment goes back on the debt",
    }
    for flag, name in names.items():
        assert name in fails(ON, {**FIXED, flag: False}), flag


def test_retry_with_key_makes_one_payment():
    keyed = engine.run(ON, {**BROKEN, "idempotency_key": True})
    bare = engine.run(ON, BROKEN)
    assert [p["debt_id"] for p in keyed["payments"]].count("debt_card") == 1
    assert [p["debt_id"] for p in bare["payments"]].count("debt_card") == 2


def test_refused_requests_name_the_field():
    cases = [
        ({"debt_id": "debt_auto", "amount": 25000}, "amount"),
        ({"debt_id": "nope", "amount": 1}, "debt_id"),
        ({"debt_id": "debt_auto", "amount": "abc"}, "amount"),
        ({"debt_id": "debt_auto", "amount": 940000, "send_on": "2027-01-08"}, "send_on"),
        ({"debt_id": "debt_auto", "amount": 940000, "color": "red"}, "color"),
    ]
    for payoff, field in cases:
        res = client.post("/api/v1/payoffs", json={"payoff": payoff})
        assert res.status_code == 422 and res.json()["error"]["field"] == field, (payoff, res.text)
    ok = client.post("/api/v1/payoffs", json={"config": {"allow_partial": True},
                                              "payoff": {"debt_id": "debt_auto", "amount": 25000}})
    assert ok.status_code == 200 and ok.json()["amount"] == 25000


def test_guide_follows_the_options():
    bare = client.post("/api/guide", json={"config": OFF}).text
    full = client.post("/api/guide", json={"config": ON, "handling": FIXED}).text
    assert "BLOCKED" in bare and "send_on" not in bare
    assert "Check: READY" not in bare and "READY" in full and "send_on?: string" in full
