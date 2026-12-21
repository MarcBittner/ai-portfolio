import pytest

from etlcalc import config, engine
from etlcalc.feeds import generate


@pytest.fixture
def cfg():
    return config.load()


def test_clean_run_passes_every_check(cfg):
    r = engine.run(cfg, "clean")
    assert r["status"] == "ok"
    assert all(c["ok"] for c in r["checks"])
    assert r["summary"]["trades"] > 0 and r["rejects"] == []


def test_weights_respect_cap_and_sum_to_one(cfg):
    r = engine.run(cfg, "tight_cap")
    w = [p["target"] for p in r["positions"]]
    assert abs(sum(w) - 1) < 1e-9
    assert max(w) <= 0.03 + 1e-9


def test_bad_feed_halts_on_reject_rate(cfg):
    r = engine.run(cfg, "bad_feed")
    assert r["status"] == "halted"
    rules = {x["rule"] for x in r["rejects"]}
    assert {"stale_price", "price_jump", "non_positive_price", "duplicate_id", "unknown_security"} <= rules
    assert "positions" not in r


def test_raised_threshold_lets_the_same_feed_through_with_rejects_accounted(cfg):
    r = engine.run(cfg, "bad_feed_tolerant")
    assert r["status"] == "ok"
    assert len(r["rejects"]) == 6
    assert next(c for c in r["checks"] if c["check"] == "rejects_explained")["ok"]


def test_trades_net_to_zero_within_threshold_skips(cfg):
    s = engine.run(cfg, "clean")["summary"]
    assert abs(s["net_cash"]) < 0.005 * (s["buy_value"] + s["sell_value"])


def test_tracking_error_is_zero_when_target_equals_benchmark():
    assert engine.tracking_error({"a": 0.0, "b": 0.0}, {"a": "Tech", "b": "Energy"}) == 0.0


def test_tilt_moves_weight_toward_value(cfg):
    rows, _ = engine.transform(generate(60, 7), cfg)
    flat = engine.target_weights(rows, {**cfg["engine"], "tilt_value": 0, "tilt_profit": 0, "max_weight": 1})
    tilted = engine.target_weights(rows, {**cfg["engine"], "max_weight": 1})
    cheapest = max(rows, key=lambda r: r["book_to_market"])["id"]
    assert tilted[cheapest] > flat[cheapest]


def test_generation_is_deterministic():
    assert generate(60, 7).prices == generate(60, 7).prices
