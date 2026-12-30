import pytest

from peakdesk.planner import plan
from peakdesk.schema import PlanRequest, parse_services


def row(result, name):
    return next(s for s in result["services"] if s["name"] == name)

def used_by_pool(result):
    return {p["gpu"]: p["serving"] + p["jobs"] + p["free"] for p in result["pools"]}

@pytest.mark.parametrize("multiplier", [0.5, 1.0, 1.3, 2.0, 3.0])
@pytest.mark.parametrize("levers", [False, True])
def test_no_pool_is_overbooked(multiplier, levers):
    result = plan(PlanRequest(multiplier=multiplier, pause_jobs=levers, use_fallback=levers))
    for pool in result["pools"]:
        assert pool["free"] >= 0
    assert used_by_pool(result) == {p["gpu"]: p["count"] for p in result["pools"]}

def test_peak_is_short_without_levers_and_met_with_them():
    without = plan(PlanRequest(multiplier=1.3, pause_jobs=False, use_fallback=False))
    with_levers = plan(PlanRequest(multiplier=1.3))
    assert without["met"] < len(without["services"])
    assert with_levers["met"] > without["met"]
    assert all(s["met"] for s in with_levers["services"] if s["priority"] == 1)

def test_a_job_that_cannot_pause_is_never_paused():
    result = plan(PlanRequest(multiplier=3.0))
    assert "LLM post-training run" not in result["paused_jobs"]

def test_short_service_reports_the_share_it_can_serve():
    result = plan(PlanRequest(multiplier=3.0))
    short = [s for s in result["services"] if not s["met"]]
    assert short
    assert all(0 <= s["served_share"] < 1 for s in short)

def test_met_service_is_inside_its_target_and_the_replay_agrees():
    for s in plan(PlanRequest(multiplier=1.0))["services"]:
        assert s["met"]
        assert s["p99_ms"] <= s["p99_target_ms"]
        assert s["replay_p99_ms"] == pytest.approx(s["p99_ms"], rel=0.15)

def test_ray_serve_config_names_every_placed_service():
    result = plan(PlanRequest(multiplier=1.0))
    for s in result["services"]:
        assert f"max_replicas: {s['replicas']}" in result["ray_serve_yaml"]
    assert result["ray_serve_yaml"].count("- name: ") == 2 * len(result["services"])

def test_csv_error_names_line_and_field():
    good = "name,owner,peak_rps,service_ms,slots,gpus_per_replica,p99_target_ms,priority,fallback_ms\n"
    with pytest.raises(ValueError, match="Line 2, peak_rps"):
        parse_services(good + "x,y,-5,10,8,1,100,1,0")
