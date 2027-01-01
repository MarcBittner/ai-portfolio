import math

from releaseguard.assign import in_new
from releaseguard.rules import Arm, decide, split_check
from releaseguard.stats import interval


def arm(users, renew=0.82, cancel=0.03, crash=0.01, trial=0.06, due=None):
    subs, free = users // 2, users - users // 2
    due = subs // 4 if due is None else due
    starts = users * 4
    crashes = round(starts * crash)
    return Arm(
        users=users, free=free, trials=round(free * trial), payments=0, subs=subs,
        cancels=round(subs * cancel), due=due, renewed=round(due * renew), starts=starts,
        crashes=crashes, starts_sq=users * 16, crashes_sq=crashes, starts_crashes=crashes * 4,
    )


def days(users_new, users_old, n=8, **new):
    return [(arm(users_new * d // n, **new), arm(users_old * d // n)) for d in range(1, n + 1)]


def test_interval_is_wider_than_a_single_look():
    low, high = interval(0.0, 0.0001, tau=0.04, alpha=0.05)
    assert math.isclose(low, -high)
    assert high > 1.96 * 0.01


def test_renewal_fall_stops_although_crashes_and_trials_improved():
    result = decide(days(8000, 72000, renew=0.73, crash=0.006, trial=0.08), share=10, margin=3)
    assert (result["verdict"], result["blocker"]) == ("stop", "renewals")
    assert result["metrics"]["crash_free"]["diff"] > 0 and result["metrics"]["trials"]["diff"] > 0


def test_a_healthy_release_with_enough_users_goes_to_everyone():
    assert decide(days(40000, 360000), share=10, margin=3)["verdict"] == "go"


def test_a_small_release_waits_and_says_how_many_more_are_needed():
    result = decide(days(600, 5400), share=10, margin=3)
    assert result["verdict"] == "wait" and result["blocker"] == "renewals"
    assert result["more"]["units"] > 0


def test_a_larger_accepted_fall_changes_the_stop():
    series = days(8000, 72000, renew=0.74)
    assert decide(series, share=10, margin=3)["verdict"] == "stop"
    assert decide(series, share=10, margin=10)["verdict"] != "stop"


def test_a_stop_stays_a_stop_when_later_days_look_better():
    series = days(8000, 72000, renew=0.70) + [(arm(8000), arm(72000))]
    result = decide(series, share=10, margin=3)
    assert result["verdict"] == "stop" and result["decided_on"] < len(series)


def test_a_wrong_split_blocks_any_verdict():
    result = decide(days(5000, 72000, renew=0.70), share=10, margin=3)
    assert (result["verdict"], result["blocker"]) == ("wait", "split")
    assert result["split"]["ok"] is False


def test_split_check_accepts_ordinary_noise():
    assert split_check(1015, 8985, 10)["ok"] is True


def test_cancellations_rising_stops():
    assert decide(days(20000, 180000, cancel=0.09), share=10, margin=3)["blocker"] == "cancellations"


def test_assignment_is_stable_and_only_grows_with_the_share():
    ten = {u for u in range(20000) if in_new("android", u, 10)}
    assert ten == {u for u in range(20000) if in_new("android", u, 10)}
    assert ten < {u for u in range(20000) if in_new("android", u, 50)}
    assert 0.09 < len(ten) / 20000 < 0.11
    assert ten != {u for u in range(20000) if in_new("ios", u, 10)}
