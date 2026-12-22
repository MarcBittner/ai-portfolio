from fastapi.testclient import TestClient

from consolidate.api import app
from consolidate.data import JOBS, PRODUCTS, RULES
from consolidate.engine import applies, portfolio

client = TestClient(app)


def product(result, key):
    return next(p for p in result["products"] if p["key"] == key)


def test_nothing_is_retirable_before_any_rule_moves():
    result = portfolio(set())
    assert result["totals"]["retirable"] == 0
    assert result["totals"]["unmarked_export_jobs"] > 0


def test_moving_every_rule_makes_every_system_retirable():
    result = portfolio({r.key for r in RULES})
    assert result["totals"] == {
        "quotes": len(JOBS), "mismatched": 0, "price_gap": 0, "unmarked_export_jobs": 0, "retirable": len(PRODUCTS),
    }


def test_every_rule_touches_at_least_one_past_job():
    for rule in RULES:
        assert any(applies(rule, job) for job in JOBS if job.product == rule.product), rule.key


def test_a_dropped_field_keeps_a_system_running_even_when_prices_match():
    prices_only = {r.key for r in RULES if r.product == "machining" and r.kind == "price"}
    machining = product(portfolio(prices_only), "machining")
    assert machining["price_gap"] == 0
    assert machining["verdict"] == "keep"


def test_small_price_gap_with_all_fields_carried_redirects():
    all_but_drying = {r.key for r in RULES if r.product == "additive"} - {"nylon-dry"}
    assert product(portfolio(all_but_drying), "additive")["verdict"] == "redirect"


def test_a_low_team_estimate_is_challenged():
    note = product(portfolio(set()), "machining")["note"]
    assert "Ask where the other 9 are" in note


def test_api_replays_and_rejects_unknown_rules():
    assert client.post("/api/replay", json={"captured": ["ti-wear"]}).status_code == 200
    assert client.post("/api/replay", json={"captured": ["nope"]}).status_code == 422
    assert client.get("/health").json() == {"status": "ok"}
    assert "what can you retire" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
