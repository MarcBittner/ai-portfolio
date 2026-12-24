import itertools
import random
from math import floor

import pytest
from helpers import conf, scenario, service

from holdesk.plan import assess
from holdesk.sample import sample


def only(result):
    [s] = result["services"]
    return s


def test_hold_cost_and_move_cost_by_hand():
    # Hold: 1000 x 50% x 60 = 30,000.
    # Move all at minute 5: 1000 x .5 x 5 = 2,500; DNS 1000 x 2 = 2,000; queue 1000^2 / 200 = 5,000.
    s = only(assess(scenario()))
    assert s["decision"] == "move_all"
    assert s["hold_lost"] == 30000
    assert s["lost"] == 9500


def test_users_beyond_the_room_stay_and_keep_failing():
    # Room 600: 2,500 + 1,200 + 600^2/200 = 1,800, and 400 x .5 x 55 = 11,000.
    s = only(assess(scenario([service(sessions_per_server=150)])))
    assert (s["decision"], s["moved"], s["left"], s["limited_by"]) == ("move_part", 600, 400, "servers")
    assert s["lost"] == 16500


def test_sign_in_queue_limits_the_move_when_it_would_outlast_the_repair():
    # The last user should not wait longer than staying costs: 10 x (.5 x 55 - 2) = 255 users.
    s = only(assess(scenario([service(signins_per_min=10)], min_saving_pct=0)))
    assert (s["moved"], s["limited_by"]) == (255, "queue")


def test_short_repair_means_hold_and_break_even_matches():
    moved = only(assess(scenario()))
    # 5 + (2 + 1000 / 200) / .5 = 19 minutes.
    assert moved["break_even"] == 19
    assert only(assess(scenario(repair=19, min_saving_pct=0)))["decision"] != "move_all"
    assert only(assess(scenario(repair=15)))["decision"] == "hold"


def test_small_saving_is_not_worth_the_risk():
    # Moving saves 20,500 of 30,000, which is 68%.
    assert only(assess(scenario(min_saving_pct=68)))["decision"] == "move_all"
    assert only(assess(scenario(min_saving_pct=69)))["decision"] == "hold"


def test_required_fix_delays_the_cutover():
    s = only(assess(scenario(west_conf=conf(cert=1), fix_minutes={"cert": 6})))
    assert s["cutover"] == 11
    assert s["lost"] == 5500 + 2000 + 5000


def test_optional_fix_is_taken_only_when_waiting_for_it_pays():
    west = conf(disabled=3)  # room 500 now, 2,000 with the servers back
    quick = only(assess(scenario(west_conf=west, fix_minutes={"members": 4})))
    slow = only(assess(scenario(west_conf=west, fix_minutes={"members": 40})))
    assert (quick["moved"], quick["cutover"]) == (1000, 9)
    assert (slow["moved"], slow["cutover"]) == (500, 5)


def test_pinned_service_stays():
    assert only(assess(scenario([service(pinned=True)])))["decision"] == "hold"


def test_dependent_service_waits_for_what_it_needs():
    extra = conf().replace("vs_a", "vs_b")
    # Service B shares the pool; its own virtual is what matters here.
    a = service(id="a", failing_pct=60)
    b = service(id="b", virtual="vs_b", needs=["a"])
    both = conf(cert=1) + "ltm virtual /Common/vs_b {\n    pool /Common/pool_a\n}\n"
    r = assess(scenario([b, a], east_conf=conf() + extra, west_conf=both, fix_minutes={"cert": 7}))
    got = {s["id"]: s for s in r["services"]}
    assert got["a"]["cutover"] == 12
    assert got["b"]["cutover"] == 12
    # Hold A and B gains nothing: 60% of moved users would fail on A instead of 50% on B.
    a["pinned"] = True
    r = assess(scenario([b, a], east_conf=conf() + extra, west_conf=both))
    assert {s["id"]: s["decision"] for s in r["services"]} == {"a": "hold", "b": "hold"}


def test_moving_everything_blind_counts_broken_services_as_fully_out():
    # Certificate expired: all 1000 fail from minute 5 to 60, after 2,500 before it.
    r = assess(scenario(west_conf=conf(cert=1)))
    assert r["plans"]["blind"]["lost"] == 2500 + 55000


def test_dependency_errors_are_refused():
    with pytest.raises(ValueError, match="circle"):
        assess(scenario([service(id="a", needs=["b"]), service(id="b", needs=["a"])]))
    with pytest.raises(ValueError, match="nope"):
        assess(scenario([service(needs=["nope"])]))


def test_sample_advice():
    r = assess(sample())
    got = {s["id"]: s for s in r["services"]}
    assert got["gateway"]["decision"] == "hold"
    assert got["broker"]["decision"] == "move_all"
    assert got["vpn"]["decision"] == "move_part"
    assert got["portal"]["decision"] == "move_all"
    plans = r["plans"]
    assert plans["advice"]["lost"] < plans["hold"]["lost"] < plans["blind"]["lost"]
    # Hold by hand: 9400x.4x90 + 3900x.55x90 + 16800x.02x90 + 1250x.3x90
    assert plans["hold"]["lost"] == 338400 + 193050 + 30240 + 33750


def exhaustive(jobs, engineers, repair, approval, dns, need):
    """Every order, every choice, no pruning. jobs: (users, failing, rate, [(fix minutes, room)])."""
    best = float("inf")
    for order in itertools.permutations(range(len(jobs))):
        if any(order.index(need[i]) > order.index(i) for i in need):
            continue
        for picks in itertools.product(*[range(-1, len(jobs[i][3])) for i in order]):
            free = [approval] * engineers
            start, share, total = {}, {}, 0.0
            for i, p in zip(order, picks, strict=True):
                n, f, rate, options = jobs[i]
                if p < 0:
                    total += n * f * repair
                    share[i], start[i] = f, 0
                    continue
                minutes, room = options[p]
                s = approval
                if minutes:
                    free.sort()
                    free[0] += minutes
                    s = free[0]
                g = share[need[i]] if i in need else 0
                s = max(s, start[need[i]]) if i in need else s
                m = max(0, min(n, room, floor(rate * ((f - g) * (repair - s) - dns) + 1e-9))) if repair > s else 0
                if m == 0:
                    total += n * f * repair
                    share[i], start[i] = f, 0
                    continue
                total += n * f * s + m * dns + m * m / (2 * rate) + ((n - m) * f + m * g) * (repair - s)
                share[i], start[i] = f * (n - m) / n, s
            best = min(best, total)
    return best


@pytest.mark.parametrize("seed", range(25))
def test_planner_matches_trying_every_order(seed):
    rnd = random.Random(seed)
    names = "abc"
    services, jobs, east, west, need = [], [], "", "", {}
    for i, name in enumerate(names):
        users, failing, rate = rnd.randint(200, 3000), rnd.randint(5, 90), rnd.randint(20, 400)
        per = rnd.randint(100, 900)
        disabled = rnd.randint(0, 3)
        cert = rnd.choice([1, 1798675200])
        own = lambda t, n=name: t.replace("_a", f"_{n}").replace("a.crt", f"{n}.crt")
        east += own(conf())
        west += own(conf(disabled=disabled, cert=cert))
        needs = ["a"] if name == "c" and rnd.random() < 0.6 else []
        if needs:
            need[i] = 0
        services.append(service(id=name, virtual=f"vs_{name}", east_users=users, failing_pct=failing,
                                signins_per_min=rate, sessions_per_server=per, needs=needs))
        base = 6 if cert == 1 else 0
        options = [(base, (4 - disabled) * per)]
        if disabled:
            options.append((base + 4, 4 * per))
        jobs.append((users, failing / 100, rate, options))
    repair = rnd.randint(20, 150)
    r = assess(scenario(services, east_conf=east, west_conf=west, repair=repair, min_saving_pct=0, engineers=1))
    assert r["plans"]["advice"]["lost"] == pytest.approx(exhaustive(jobs, 1, repair, 5, 2, need), abs=1)


def test_headline_after_some_services_have_moved():
    s = sample()
    s.services = [x.model_copy(update={"east_users": 0} if x.id == "broker" else {"pinned": True}) for x in s.services]
    text = assess(s)["headline"]
    assert "Zero trust broker" in text
    assert "every service at East" not in text


def test_no_engineer_is_given_two_fixes_at_once():
    s = sample()
    for engineers in (1, 2, 3):
        r = assess(s.model_copy(update={"engineers": engineers}))
        steps = sorted((f["engineer"], f["start"], f["end"]) for x in r["services"] for f in x["schedule"])
        assert all(1 <= who <= engineers for who, _, _ in steps)
        for (who, _, end), (other, start, _) in itertools.pairwise(steps):
            assert who != other or end <= start


def test_the_reason_gives_a_clock_time():
    # Cutover 09:05, DNS 2 minutes, 1000 users at 100 a minute.
    assert "signed in by 09:17" in only(assess(scenario()))["reason"]
