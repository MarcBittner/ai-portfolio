from fastapi.testclient import TestClient

from triage.api import create_app

c = TestClient(create_app())


def test_health_and_page():
    assert c.get("/health").json()["ok"]
    assert "Slow endpoint triage" in c.get("/").text


def test_report_stages():
    a, b = c.get("/api/report/naive").json(), c.get("/api/report/single").json()
    assert a["grand_total_cents"] == b["grand_total_cents"]
    assert (a["queries"], b["queries"]) == (121, 1)
    assert c.get("/api/report/nope").status_code == 404


def test_rates_modes_match():
    a, b = c.get("/api/rates/scan").json(), c.get("/api/rates/bisect").json()
    assert a["commission_cents"] == b["commission_cents"]
    assert c.get("/api/rates/x").status_code == 404


def test_payout_idempotency_header():
    h = {"Idempotency-Key": "demo-0001"}
    c.post("/api/payouts/reset")
    first = c.post("/api/payouts", json={"cents": 900, "fail_first": 1}, headers=h).json()
    again = c.post("/api/payouts", json={"cents": 900, "fail_first": 1}, headers=h).json()
    assert first["status"] == "paid" and not first["replayed"]
    assert again["replayed"] and again["gateway_sends"] == 1 and again["ledger_rows"] == 1
    assert c.post("/api/payouts", json={"cents": 900}).status_code == 422


def test_architecture_adapters_agree():
    assert c.get("/api/architecture").json()["same_totals_across_adapters"]
