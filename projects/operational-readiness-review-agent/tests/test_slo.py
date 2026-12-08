from orr import slo
from orr.data import SERVICES


def test_error_budget_arithmetic_by_hand():
    s = SERVICES["edge-function-runtime"]["slo"]
    b = slo._budget(s["good"], s["total"], 99.5)
    assert b["allowed_bad"] == 4_400_000 and b["bad"] == 4_100_000
    assert b["consumed_pct"] == 93.2 and b["remaining_pct"] == 6.8
    assert b["allowed_minutes"] == 216.0


def test_policy_states_follow_remaining_budget():
    assert [slo.policy_state(x)["state"] for x in (80, 50.1, 50, 30, 25, 5, 0, -75)] == ["green", "green", "yellow", "yellow", "orange", "orange", "red", "red"]


def test_exhausted_service_gets_a_release_freeze():
    p = slo.propose("realtime-fanout")
    assert p["policy"]["state"] == "red" and "Feature releases stop" in p["policy"]["rule"]
    assert p["slis"][0]["remaining_pct"] == -75.0


def test_tier_sets_the_target_and_worst_sli_sets_the_policy():
    assert [x["target"] for x in slo.propose("edge-function-runtime")["slis"]] == [99.5, 95.0]
    p = slo.propose("backup-scheduler")
    assert p["policy"]["state"] == "orange" and p["slis"][1]["policy"]["state"] == "green"


def test_burn_rate_rules_use_the_standard_multiwindow_pairs():
    p = slo.propose("auth-token-service")
    assert [(r["burn_rate"], r["long"], r["short"]) for r in p["burn_rules"]] == [(14.4, "1h", "5m"), (6.0, "6h", "30m"), (1.0, "3d", "6h")]
    assert "> 0.0144" in p["rules_yaml"] and "avg_over_time(auth_token_service:error_ratio[5m])" in p["rules_yaml"]
