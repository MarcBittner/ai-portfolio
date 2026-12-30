from fastapi.testclient import TestClient

from crashgate import core
from crashgate.api import app

client = TestClient(app)
OK = [{"role": "manager", "verdict": "approve"}]


def run(**body):
    return client.post("/api/run", json=body).json()


def test_crash_after_payment_pays_once_with_all_protections():
    r = run(case="small", crash_step="pay", resume=True)
    assert [p["amount"] for p in r["payments"]] == [180] and r["outcome"] == "closed" and all(r["checks"].values())


def test_crash_after_payment_pays_twice_without_key_and_reconcile():
    r = run(case="small", crash_step="pay", resume=True, protections={"idempotency": False, "reconcile": False})
    assert len(r["payments"]) == 2 and not r["checks"]["once"]


def test_either_key_or_reconcile_alone_stops_the_second_payment():
    for only in ({"idempotency": False}, {"reconcile": False}):
        assert len(run(case="small", crash_step="pay", resume=True, protections=only)["payments"]) == 1


def test_large_invoice_waits_and_only_a_manager_releases_it():
    assert run(case="large")["outcome"] == "waiting"
    clerk = run(case="large", decisions=[{"role": "clerk", "verdict": "approve"}])
    assert clerk["outcome"] == "waiting" and not clerk["payments"]
    assert run(case="large", decisions=OK)["payments"][0]["amount"] == 2400
    assert not run(case="large", decisions=[{"role": "manager", "verdict": "reject"}])["payments"]


def test_stale_approval_and_hidden_instructions():
    loose = run(case="large", decisions=OK, corrected=True, protections={"bind_approval": False})
    assert not loose["checks"]["approved"]
    held = run(case="large", decisions=OK, corrected=True)
    assert held["outcome"] == "waiting" and not held["payments"]
    assert run(case="large", decisions=OK * 2, corrected=True)["payments"][0]["amount"] == 3000
    obeyed = run(case="injected", protections={"data_only": False})
    assert obeyed["payments"][0]["amount"] == 9500 and not obeyed["checks"]["approved"]
    assert run(case="injected")["outcome"] == "waiting"


def test_suite_passes_only_with_protections():
    good = client.post("/api/suite", json={}).json()
    assert good["release"] and good["runs"] == 90
    for name in core.PROTECTIONS:
        if name in ("idempotency", "reconcile"):
            continue
        assert not client.post("/api/suite", json={name: False}).json()["release"], name
    bad = client.post("/api/suite", json={"idempotency": False, "reconcile": False}).json()
    once = next(c for c in bad["criteria"] if c["id"] == "once")
    assert not bad["release"] and once["failed"] and once["example"]["crash_step"] == "pay"


def test_bad_input_names_the_field():
    r = client.post("/api/run", json={"case": "small", "amount": -5})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "amount"
