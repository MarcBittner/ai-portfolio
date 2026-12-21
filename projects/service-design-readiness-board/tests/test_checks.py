import pytest

from sdrb import checks


def test_final_sample_ships_clean():
    r = checks.review(checks.SAMPLES[2]["facts"])
    assert r["verdict"] == "SHIP" and r["findings"] == [] and r["score"] == r["checks_run"] == 23


@pytest.mark.parametrize(
    "cid,key,val",
    [
        ("idempotency", "idempotency_keys", False),
        ("double-entry", "double_entry", False),
        ("restore", "restore_tested", False),
        ("authz", "object_authz", False),
        ("recon-metric", "recon_metric", False),
        ("rollout", "rollout", "big-bang"),
        ("migrations", "migrations", "manual"),
        ("slo", "slo_defined", False),
    ],
)
def test_each_check_fires_on_its_own_mutation(cid, key, val):
    r = checks.review({**checks.BASE_OK, key: val})
    assert cid in {f["id"] for f in r["findings"]}


def test_load_test_needs_one_and_a_half_times_peak():
    assert (
        checks.review({**checks.BASE_OK, "peak_rps": 1000, "load_tested_rps": 1499})["findings"][0]["id"] == "load-test"
    )
    assert checks.review({**checks.BASE_OK, "peak_rps": 1000, "load_tested_rps": 1500})["findings"] == []


def test_verdict_thresholds():
    assert checks.review({**checks.BASE_OK, "tracing": False})["verdict"] == "SHIP WITH CONDITIONS"
    assert checks.review({**checks.BASE_OK, "idempotency_keys": False})["verdict"] == "HOLD"
    three_high = {**checks.BASE_OK, "multi_az": False, "slo_defined": False, "pii_encrypted": False}
    assert checks.review(three_high)["verdict"] == "HOLD"
    two_high = {**checks.BASE_OK, "multi_az": False, "pii_encrypted": False}
    assert checks.review(two_high)["verdict"] == "SHIP WITH CONDITIONS"


def test_samples_progress():
    verdicts = [checks.review(s["facts"])["verdict"] for s in checks.SAMPLES]
    assert verdicts == ["HOLD", "SHIP WITH CONDITIONS", "SHIP"]


def test_plan_orders_dependencies_and_finds_critical_path():
    p = checks.plan({**checks.BASE_OK, "slo_defined": False, "burn_alerts": False, "rollout": "big-bang"})
    day = {s["id"]: s["finish_day"] for s in p["steps"]}
    assert day["slo"] < day["burn-alerts"] and day["slo"] < day["rollout"]
    assert p["critical_path_days"] == day["rollout"] == 4 and p["effort_days"] == 6
    assert p["parallel_lanes"] == 1.5


def test_plan_ignores_closed_dependencies():
    p = checks.plan({**checks.BASE_OK, "burn_alerts": False})
    assert p["steps"][0]["after"] == [] and p["critical_path_days"] == 2


def test_missing_facts_count_as_open():
    assert len(checks.review({})["findings"]) == 23
