import pytest
from fastapi.testclient import TestClient

from releasedesk.app import app
from releasedesk.plan import build

FIXES = {"order-gateway.max_orders_per_second": "500", "pricing-engine.quote_stale_ms": "100",
         "risk-service.max_order_notional": "1000000", "pricing-engine.book_depth": "10"}
UP = {"risk-service": "3.8.0"}


def keys(plan):
    return {f["key"] for f in plan["findings"] if f["level"] == "block"}


def test_first_check_blocks_on_dependency_and_loose_limits():
    p = build("QA")
    assert not p["ready"] and not p["documents"]
    assert keys(p) == {"risk-service", "order-gateway.max_orders_per_second", "pricing-engine.quote_stale_ms",
                       "risk-service.max_order_notional"}


def test_environment_values_never_travel():
    p = build("QA")
    row = next(r for r in p["options"] if r["id"] == "order-gateway.venue_endpoint")
    assert row["new"] == "cert.venue.test:9001"
    wrong = build("QA", overrides={"risk-service.db_host": "db.prod.internal"})
    assert "risk-service.db_host" in keys(wrong)


def test_repaired_release_is_ready_and_writes_documents():
    p = build("QA", overrides=FIXES, upgrades=UP)
    assert p["ready"], p["findings"]
    assert 'risk-service: "3.8.0"' in p["documents"]["Ansible variables"]
    assert "pricing-engine: 5.1.4 -> 5.2.0" in p["documents"]["Release notes"]


def test_new_option_without_a_value_blocks():
    p = build("QA", overrides={**FIXES, "pricing-engine.book_depth": ""}, upgrades=UP)
    assert keys(p) == {"pricing-engine.book_depth"}


def test_approval_clears_a_looser_limit_but_not_the_range():
    p = build("QA", upgrades=UP, approved={"order-gateway.max_orders_per_second"})
    assert "order-gateway.max_orders_per_second" in keys(p)
    ok = build("QA", upgrades=UP, overrides={"order-gateway.max_orders_per_second": "900"},
               approved={"order-gateway.max_orders_per_second"})
    assert "order-gateway.max_orders_per_second" not in keys(ok)


@pytest.mark.parametrize("day,clock,blocked", [("Thursday", "09:29", False), ("Thursday", "09:30", True),
                                               ("Thursday", "15:59", True), ("Thursday", "16:00", False),
                                               ("Saturday", "10:30", False)])
def test_no_production_restart_in_trading_hours(day, clock, blocked):
    assert ("window" in keys(build("Staging", day, clock))) is blocked


def test_api_refuses_bad_input():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    r = c.post("/api/plan", json={"overrides": {"risk-service.max_order_notional": "lots"}})
    assert r.status_code == 422 and "max_order_notional" in r.json()["detail"]
    assert c.post("/api/plan", json={"clock": "25:00"}).status_code == 422


def test_an_unset_setting_is_never_written_as_none():
    plan = build("QA", upgrades={"risk-service": "3.8.0"}, overrides={
        "order-gateway.max_orders_per_second": "500", "pricing-engine.quote_stale_ms": "100",
        "risk-service.max_order_notional": "1000000"})
    docs = plan["documents"]
    assert "pricing-engine.book_depth: not set -> 10" in docs["Release notes"]
    assert "Remove pricing-engine.book_depth (not set before this release)" in docs["Runbook"]
    assert not any("None" in text or "null" in text for text in docs.values())
