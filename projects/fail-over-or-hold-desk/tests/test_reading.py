import pytest
from helpers import scenario, service

from holdesk.plan import assess
from holdesk.reading import take_reading
from holdesk.sample import sample


def test_on_plan_reading_says_go_on():
    # Minute 6 after cutover: (6 - 2) x 100 = 400 expected.
    r = take_reading(scenario(), "a", 6, 400, 0)
    assert r["expected"] == 400
    assert r["verdict"] == "continue"


def test_slow_sign_ins_send_the_waiting_users_back():
    # 40 in after 6 min = 10 a minute; 960 still wait. 49 minutes of repair left.
    # Keep going: 960^2 / 20 = 46,080.
    # Send back: 960 x 2 + 960^2 / 200 + 960 x .5 x 49 = 1,920 + 4,608 + 23,520 = 30,048.
    r = take_reading(scenario(), "a", 6, 40, 0)
    costs = {o["id"]: o["lost"] for o in r["options"]}
    assert costs["continue"] == 46080
    assert costs["return_waiting"] == 30048
    assert r["verdict"] == "return_waiting"


def test_users_failing_on_the_standby_mean_full_back_out():
    # All 400 connected users fail there; bringing them back leaves half of them failing.
    r = take_reading(scenario(), "a", 6, 400, 100)
    assert r["verdict"] == "back_out"


def test_nobody_connected_cannot_continue():
    r = take_reading(scenario(), "a", 6, 0, 0)
    assert next(o for o in r["options"] if o["id"] == "continue")["lost"] is None
    assert r["verdict"] != "continue"


def test_too_early_to_judge_before_dns_has_moved():
    r = take_reading(scenario(), "a", 2, 0, 0)
    assert r["verdict"] == "wait"
    assert r["next"] is None


@pytest.mark.parametrize("svc,connected", [("nope", 10), ("a", 1001)])
def test_impossible_readings_are_refused(svc, connected):
    with pytest.raises(ValueError):
        take_reading(scenario(), svc, 6, connected, 0)


def test_service_on_hold_has_no_reading():
    with pytest.raises(ValueError, match="not moving"):
        take_reading(scenario([service(pinned=True)]), "a", 6, 1, 0)


def test_replanning_carries_time_users_and_the_measured_rate():
    before = sample()
    plan = {s["id"]: s for s in assess(before)["services"]}
    r = take_reading(before, "vpn", 10, 480, 0)
    after = r["next"]
    vpn = next(s for s in after.services if s.id == "vpn")
    assert vpn.signins_per_min == 60  # 480 / (10 - 2)
    assert vpn.east_users == 9400 - 480
    assert vpn.west_users == 1100 + 480
    gone = plan["vpn"]["cutover"] + 10
    assert (after.elapsed, after.repair) == (before.elapsed + gone, before.repair - gone)
    again = {s["id"]: s for s in assess(after)["services"]}
    assert again["broker"]["decision"] == "done"
    assert again["vpn"]["moved"] < plan["vpn"]["moved"] - 480
    # The finished certificate copy is in the configuration now.
    assert not [f for f in again["broker"]["findings"] if f["kind"] == "cert"]


def test_backed_out_service_is_kept_where_it_is():
    after = take_reading(scenario(), "a", 6, 400, 100)["next"]
    assert after.services[0].pinned
    assert after.services[0].east_users == 1000
