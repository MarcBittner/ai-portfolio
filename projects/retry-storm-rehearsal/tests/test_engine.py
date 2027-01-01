"""Cases worked out by hand. Capacity is pods x slots / service time = 4 x 8 / 0.08 s = 400 calls/s."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from retrystorm.engine import calls_per_request, run
from retrystorm.model import Action, Client, Hop, Pool, System, Trigger

SLOW = Trigger("slow", factor=4, seconds=60)


def chain(edge_timeout=10.0, sdk=3):
    edge = Hop("edge", tries=3, per_try=3.0, timeout=edge_timeout, retry_timeout=True, retry_status=True)
    mesh = Hop("mesh", tries=3, per_try=1.0, retry_timeout=True, retry_reset=True)
    return System(280, Client(tries=sdk, timeout=30, backoff=0.5), [edge, mesh], Pool(4, 8, 0.08, 2048))


def test_three_tries_on_three_layers_make_27_calls():
    # mesh: calls at 0, 1.01, 2.05 fit in the edge's 3 s try; three edge tries end at 9.05 < 10; three SDK tries.
    assert calls_per_request(chain()) == 27


def test_an_overall_timeout_cuts_the_tries_that_do_not_fit():
    # edge 5 s: first try 3 calls, second starts at 3.01 and sends at 3.01 and 4.03 before 5 s. 5 per SDK try.
    assert calls_per_request(chain(edge_timeout=5.0)) == 15
    assert calls_per_request(chain(edge_timeout=5.0, sdk=1)) == 5


def test_below_capacity_over_tries_it_comes_back_alone(one_hop):
    # 400 / 3 = 133/s is the most it can carry while everybody retries. 100/s x 3 = 300 < 400.
    # Slow x8 leaves 50/s for 60 s, which fills the backlog of 4 x 2048 = 8192.
    out = run(one_hop(rate=100), replace(SLOW, factor=8), after=240)
    assert out.recovered
    # The backlog holds 8192 at the end of the trigger and drains at 400 - 300 = 100/s. Work is useful
    # again when the wait is under the 1 s try, at 400 waiting: (8192 - 400) / 100 = 78 s.
    assert out.recovery_s == pytest.approx(78, abs=12)


def test_above_it_the_storm_outlives_its_cause(one_hop):
    # 180/s x 3 = 540 > 400: the backlog never drains although 180/s is under half the capacity.
    out = run(one_hop(rate=180), SLOW, after=240)
    assert not out.recovered
    tail = out.buckets[-8:-2]
    assert sum(b.good for b in tail) == 0
    # It sends three calls a request, for ever.
    assert sum(b.calls for b in tail) / len(tail) == pytest.approx(540, rel=0.05)


def test_without_retries_the_same_load_comes_back(one_hop):
    # 280 < 400 with one try: the backlog drains at 120/s: (8192 - 400) / 120 = 65 s.
    out = run(one_hop(rate=280, tries=1), SLOW, after=180)
    assert out.recovered
    assert out.recovery_s == pytest.approx(65, abs=12)


def test_a_short_blip_does_not_tip_it(one_hop):
    # Slow x4 leaves 100/s. 180/s in: 80/s pile up. Under 1 s the wait stays far below the 1 s try.
    assert run(one_hop(rate=180), replace(SLOW, seconds=0.5), after=60).recovered


def test_capping_what_is_in_flight_lets_it_come_back(one_hop):
    # Slowed down the pool does 100/s, so 64 in flight take 0.64 s + 0.32 s: inside the 1 s try even then.
    # Nobody leaves early, no work is wasted, and it is well again within one 5 s step.
    out = run(one_hop(rate=280, conn_limit=64, pending_limit=0), SLOW, after=90)
    assert out.recovered
    assert out.recovery_s <= 5
    # During the trigger 100 of 280 a second still get their answer.
    during = [b for b in out.buckets if 20 <= b.start < 65]
    assert sum(b.good for b in during) / len(during) / 5 == pytest.approx(100, rel=0.1)


def test_a_cap_under_what_the_load_needs_starves_it(one_hop):
    # 280/s x 0.08 s = 22.4 calls are always in flight. 16 carry at most 200/s, for ever short.
    out = run(one_hop(rate=280, conn_limit=16, pending_limit=0), SLOW, after=90)
    assert not out.recovered


def test_waiting_for_a_connection_does_not_use_up_the_try(one_hop):
    # Two at a time at 0.08 s = 25/s, and the timer only starts with a connection. 20/s with a burst of
    # 3 x 20 for 2 s leaves up to 70 waiting, 2.8 s at 25/s: longer than a 1 s try, and still answered.
    system = one_hop(rate=20, tries=1, pods=1, slots_per_pod=2, conn_limit=2, pending_limit=1000)
    assert run(system, Trigger("spike", factor=3, seconds=2), after=60).bad == 0


def test_a_cap_looser_than_the_timeout_does_not_help(one_hop):
    # 1200 connections = 3 s of work for callers who leave after 1 s.
    assert not run(one_hop(rate=280, conn_limit=1200, pending_limit=0), SLOW, after=180).recovered


def test_shedding_enough_recovers_and_too_little_does_not(one_hop):
    # Edge shedding p of 280/s leaves 280(1-p) x 3 calls. Under 400/s needs p > 52 %.
    system = one_hop(rate=280)
    system = replace(system, hops=[Hop("edge"), *system.hops])
    hold = {"kind": "shed", "at": 60, "seconds": 200}
    assert run(system, SLOW, Action(share=0.7, **hold), after=360).recovered
    assert not run(system, SLOW, Action(share=0.3, **hold), after=360).recovered


def test_a_fault_on_a_route_switches_off_its_own_retries(one_hop):
    # Here the shed route is also the one that retries. 280 x 0.7 x 1 try = 196 < 400, so 30 % is enough.
    out = run(one_hop(rate=280), SLOW, Action("shed", at=60, share=0.3, seconds=200), after=360)
    assert out.recovered


def test_restart_answers_nobody_until_pods_are_ready(one_hop):
    out = run(one_hop(rate=100), Trigger("slow", 1, 5), Action("restart", at=5, ready_s=20), after=90)
    down = [b for b in out.buckets if 20 <= b.start < 40]
    assert sum(b.good for b in down) == 0
    assert out.recovered


def test_losing_half_the_pods_halves_the_work_done(one_hop):
    # Two of four pods: 200/s left, 280/s wanted, one try each.
    out = run(one_hop(rate=280, conn_limit=64, pending_limit=0), Trigger("pods", 2, 60), after=60)
    during = [b for b in out.buckets if 20 <= b.start < 65]
    assert sum(b.good for b in during) / len(during) / 5 == pytest.approx(200, rel=0.1)
    assert out.recovered


def test_more_pods_help_only_past_rate_times_tries(one_hop):
    # 280 x 3 = 840 calls/s; 7 pods give 700/s, 10 pods give 1000/s.
    def scaled(pods):
        return run(one_hop(), SLOW, Action("scale", at=60, pods=pods, ready_s=20), after=240).recovered

    assert not scaled(7)
    assert scaled(10)


def test_budget_counts_bad_answers(one_hop):
    out = run(one_hop(rate=180), SLOW, after=240)
    stuck = [b for b in out.buckets if b.start >= 100 and b.start < 200]
    assert sum(b.bad for b in stuck) == pytest.approx(180 * 100, rel=0.05)


def test_same_input_same_result(one_hop):
    assert run(one_hop(), SLOW, after=60) == run(one_hop(), SLOW, after=60)


def test_the_replay_matches_what_envoy_and_gunicorn_did():
    import retrystorm.main as web

    asis, capped = web._measured()["runs"]
    # Stuck for real: the pool finishes 397 calls a second and no request gets its answer.
    after = [i for i, t in enumerate(asis["start"]) if t >= 65]
    assert sum(asis["measured"][i] for i in after) == sum(asis["replayed"][i] for i in after) == 0
    assert sum(asis["worked"][i] for i in after) / len(after) > 380
    for real, replayed in zip(capped["measured"], capped["replayed"], strict=True):
        assert replayed == pytest.approx(real, abs=30)


def test_the_measured_file_says_where_it_comes_from():
    data = json.loads((Path(__file__).parents[1] / "src/retrystorm/measured.json").read_text())
    assert "Envoy" in data["where"] and data["when"]
