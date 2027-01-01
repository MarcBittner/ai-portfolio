import pytest

from retrystorm import advice
from retrystorm.manifests import Facts, parse, sample
from retrystorm.model import Trigger

SLOW = Trigger("slow", 4, 45)


@pytest.fixture(scope="module")
def ways():
    return {w.key: w for w in advice.ways_out(sample(), Facts(), SLOW, act_after=120)}


@pytest.fixture(scope="module")
def fixes():
    return {f.key: f for f in advice.fixes(sample(), Facts(), SLOW, pod_cost=150)}


def test_first_look_says_what_is_wrong():
    look = advice.rehearse(sample(), Facts(), SLOW, slo=99.9)
    assert look.calls_on_paper == 27 and look.calls_per_request == 27
    assert look.capacity == 400
    # 400 calls/s shared by 27 calls a request: 14.8 requests/s.
    assert look.safe_rate == pytest.approx(14.8, abs=0.05)
    assert not look.outcome.recovered
    # All requests fail: 30 days x 0.1 % = 43.2 minutes until the month's budget is gone.
    assert look.minutes_to_empty == pytest.approx(43.2)


def test_waiting_and_scaling_do_not_end_it(ways):
    assert not ways["wait"].recovered
    # Ten pods give 1000 calls/s. It needs 280 x 27 = 7560.
    assert ways["scale"].pods == 10 and not ways["scale"].recovered


def test_the_shed_it_names_works_and_ten_points_less_does_not(ways):
    shed = ways["shed"]
    assert shed.recovered
    assert shed.patch.count("fault:") == 1
    less = advice.try_shed(sample(), Facts(), SLOW, 120, shed.share - 0.1, shed.seconds)
    assert not less.recovered


def test_restarting_all_at_once_empties_the_backlog_and_rolling_does_not(ways):
    assert ways["restart"].recovered and not ways["roll"].recovered
    # Nobody is answered for the 20 s the pods need: 280 x 20 = 5600, less the last ones whose retry gets through.
    assert ways["restart"].lost == pytest.approx(5600, rel=0.15)


def test_every_way_out_is_counted_over_the_same_minutes(ways):
    assert len({w.counted_s for w in ways.values()}) == 1
    assert ways["wait"].lost == pytest.approx(280 * ways["wait"].counted_s, rel=0.02)


def test_the_cap_window():
    # Floor: 280 x 0.08 x 1.2 = 26.9 calls in flight. Ceiling: slowed to 100/s, 1 s of work = 100.
    w = advice.cap_window(parse(sample(), Facts()), SLOW)
    assert (w.floor, w.ceiling) == (27, 100)
    # Six callers: 64 // 6 = 10 connections each, and 80 in flight in all leaves 3 each to wait.
    assert (w.connections, w.pending) == (10, 3)


def test_no_cap_fits_when_the_load_needs_more_than_the_timeout_allows():
    # Slowed 20 times the pool does 20/s: 20 calls fit in 1 s and the load needs 27 in flight.
    got = parse(sample(), Facts())
    assert advice.cap_window(got, Trigger("slow", 20, 45)).connections is None


def test_fewer_retries_alone_do_not_save_it(fixes):
    # Edge retries off leaves 9 calls a request: 280 x 9 = 2520 > 400.
    assert fixes["edge"].calls_per_request == 9 and not fixes["edge"].recovered


def test_the_cap_saves_it_and_is_recommended(fixes):
    assert fixes["cap"].recovered
    assert [f.key for f in fixes.values() if f.recommended] == ["cap"]
    assert parse(fixes["cap"].manifests, Facts()).system.pool.conn_limit == 60


def test_pods_work_but_cost(fixes):
    pods = fixes["pods"]
    assert pods.recovered
    # One pod does 100 calls/s, 25 while slowed. 280 / 25 = 11.2, so 12 pods never fall behind at all.
    assert pods.pods == 12 and pods.lost == 0
    assert pods.cost == (pods.pods - 4) * 150


def test_a_healthy_service_gets_no_alarm():
    calm = Facts(rate=10)
    assert advice.rehearse(sample(), calm, SLOW).outcome.recovered
    assert advice.tipping_point(sample(), calm, SLOW) is None


def test_the_tipping_point_is_shorter_than_the_trigger():
    t = advice.tipping_point(sample(), Facts(), SLOW)
    assert 1 <= t < 45
    assert not advice.rehearse(sample(), Facts(), Trigger("slow", 4, t)).outcome.recovered
    if t > 1:
        assert advice.rehearse(sample(), Facts(), Trigger("slow", 4, t - 1)).outcome.recovered


def test_the_capped_service_holds_up_to_its_own_capacity(fixes):
    # Capacity is 400/s. 30 % more traffic is 364, 40 % more is 392, 50 % more is 420.
    assert advice.holds_to(fixes["cap"].manifests, Facts(), SLOW) == pytest.approx(392)
    assert advice.holds_to(sample(), Facts(), SLOW) is None


def test_settings_are_not_blamed_for_an_outage_they_do_not_prolong():
    # With every pod gone for a minute calls fail at once, nothing piles up, and it comes back alone.
    gone = Trigger("pods", 4, 60)
    assert advice.rehearse(sample(), Facts(), gone).outcome.recovered
    found = {f.key: f for f in advice.fixes(sample(), Facts(), gone)}
    # No setting helps, so only more pods are offered: 280 / 100 = 3 must be left when four are gone.
    assert [k for k, f in found.items() if f.recommended] == ["pods"]
    assert found["pods"].pods == 7
