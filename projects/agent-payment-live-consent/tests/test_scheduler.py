"""Load: nothing begun is slowed, newcomers are told or turned away, a dead server loses nothing."""
import pytest

from liveyes.scheduler import Scheduler
from liveyes.sim import LEVELS, run


def fleet(**kw):
    return Scheduler(**({"per_server": 2, "min_servers": 2, "max_servers": 4, "boot_s": 40, "max_wait_s": 20,
                         "session_s": 10} | kw))


def test_a_server_never_holds_more_than_its_places():
    s = fleet()
    outcomes = [s.arrive(i, now=0)[0] for i in range(20)]
    assert max(len(v.sessions) for v in s.servers.values()) <= 2
    assert {"started", "waiting", "turned_away"} >= set(outcomes) and "turned_away" in outcomes


def test_newcomers_are_told_a_wait_within_the_limit():
    s = fleet(session_s=2)
    for i in range(20):
        outcome, wait = s.arrive(i, now=0)
        if outcome == "waiting":
            assert 0 < wait <= 20


def test_new_servers_take_40_seconds():
    s = fleet()
    for i in range(6):
        s.arrive(i, now=0)
    s.tick(1)
    assert len(s.servers) > 2
    s.tick(40)
    assert sum(v.state == "ready" for v in s.servers.values()) == 2
    s.tick(41)
    assert sum(v.state == "ready" for v in s.servers.values()) > 2


def test_sessions_of_a_dead_server_go_on_elsewhere_first():
    s = fleet(min_servers=3)
    for i in range(4):
        assert s.arrive(i, now=0)[0] == "started"
    dead = s.placed[0]
    moved = s.kill(dead, now=1)
    assert moved and all(s.placed[sid] != dead for sid in moved)


def test_a_server_is_emptied_before_it_is_switched_off():
    s = fleet()
    for i in range(6):
        s.arrive(i, now=0)
    s.tick(1)
    s.tick(50)
    for i in range(6):
        if i in s.placed:
            s.finish(i, now=50)
    for t in range(51, 200):
        for sid in s.tick(t):
            s.finish(sid, now=t)
        assert all(s.placed[x] in s.servers for x in s.placed)
    assert len(s.servers) == 2


@pytest.mark.parametrize("level", LEVELS)
def test_load_run(level):
    out = run(level)
    assert out["arrived"] == out["served"] + out["turned_away"]
    assert out["fullest_server"] <= out["places_per_server"]
    assert out["asked_again"] == 0 and out["dropped_half_way"] == 0
    assert out["moved"] > 0 and out["answers_kept"] > 0
    assert out["switched_off_with_sessions"] == 0


def test_verdicts_do_not_change_with_load():
    verdicts = [{k: v["verdict"] for k, v in run(level)["by_request"].items()} for level in LEVELS]
    assert all(v == verdicts[0] for v in verdicts)
    for level in LEVELS:
        assert all(v["other_verdicts"] == 0 for v in run(level)["by_request"].values())


def test_cost_sum_adds_up():
    c = run(300)["cost"]
    assert c["per_session"] == pytest.approx((c["servers_usd"] + c["model_usd"] + c["media_usd"]) / run(300)["served"])


def test_the_load_run_carries_the_chosen_number_once_servers_are_up():
    from liveyes import sim

    for level in (50, 300, 1000):
        o = sim.run(level)
        assert abs(o["open_last_minute"] - level) <= level * 0.03
        assert o["turned_away_late"] == 0
    o = sim.run(2000)
    assert o["open_last_minute"] <= o["most_places"] < 2000
    assert 0 < o["turned_away_late"] < o["turned_away"]
