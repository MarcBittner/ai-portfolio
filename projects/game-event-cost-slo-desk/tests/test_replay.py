import pytest

from gamecost import pipelines
from gamecost.evaluate import run
from gamecost.narrate import check, facts, template
from gamecost.pipelines import Setting
from gamecost.replay import Rejected, replay, verify
from gamecost.tuner import one_step, parse, search

GAME = pipelines.get("GAMEPLAY_EVENTS")
ADS = pipelines.get("AD_REVENUE_EVENTS")
RECEIPTS = pipelines.get("STORE_RECEIPTS")


def test_live_ops_peak_is_in_the_traffic():
    h = GAME.hourly()
    assert max(h) == h[19] and h[19] > 2.5 * h[3]
    assert sum(h) == pytest.approx(GAME.events_per_day)


def test_current_settings_meet_their_slos():
    for p in pipelines.PIPELINES:
        r = replay(p, p.current)
        assert r["completeness"] >= p.completeness_slo
        assert r["freshness_p95_min"] <= p.freshness_slo_min


def test_under_provisioned_stream_drops_at_peak_only():
    r = replay(GAME, Setting(32, 60, 2, "XSMALL", 0.25))
    assert r["dropped"] > 0
    off_peak = replay(GAME, Setting(32, 60, 2, "XSMALL", 0.25))["freshness_by_hour"][3]
    assert off_peak < GAME.freshness_slo_min


def test_slow_merge_breaks_freshness():
    with pytest.raises(Rejected, match="freshness"):
        verify(ADS, Setting(12, 60, 10, "XSMALL"))


def test_sampling_revenue_is_refused():
    with pytest.raises(Rejected, match="sampling is not allowed"):
        verify(ADS, Setting(12, 60, 5, "XSMALL", 0.5))


@pytest.mark.parametrize("bad", [Setting(0, 60, 1, "XSMALL"), Setting(4, 30, 1, "XSMALL"),
                                 Setting(4, 60, 0, "XSMALL"), Setting(4, 60, 1, "HUGE"),
                                 Setting(4, 60, 1, "XSMALL", 1.5)])
def test_invalid_settings(bad):
    with pytest.raises(Rejected):
        replay(GAME, bad)


def test_search_gameplay_saves_and_keeps_headroom():
    best = search(GAME)["best"]
    assert best["saving_pct"] > 50
    assert best["freshness_p95_min"] <= GAME.freshness_slo_min - 3
    assert best["completeness"] >= GAME.completeness_slo


def test_search_ads_moves_off_on_demand_without_sampling():
    best = search(ADS)["best"]
    assert best["setting"]["shards"] != "on_demand" and best["setting"]["debug_keep"] == 1.0
    assert best["freshness_p95_min"] <= ADS.freshness_slo_min


def test_receipts_abstain_with_reasons():
    found = search(RECEIPTS)
    assert found["best"] is None
    assert all("passes" not in s["reason"] for s in found["one_step"])


def test_one_step_explains_the_shard_floor():
    steps = {s["knob"]: s for s in one_step(GAME, Setting(**search(GAME)["best"]["setting"]))}
    assert "drops" in steps["shards"]["reason"]


def test_parse_model_reply():
    s = parse('Sure: {"shards": "on-demand", "flush_s": 120, "interval_min": 5, '
              '"size": "small", "debug_keep": 1}')
    assert s.shards == "on_demand" and s.size == "SMALL"
    with pytest.raises(ValueError):
        parse("no json here")


def test_number_check_on_roadmap_note():
    cur, pick = replay(GAME, GAME.current), search(GAME)["best"]
    f = facts(GAME, cur, pick)
    assert check(template(f), f) == []
    assert check("This saves 99% and $1,000,000 a year.", f)


def test_eval_gate():
    e = run()
    assert e["gate"] and e["total"] == 7
