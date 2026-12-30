import pytest
from fastapi.testclient import TestClient

from clustermove import planner
from clustermove.api import app
from clustermove.samples import SAMPLE

HEADER = ",".join(planner.COLUMNS) + "\n"


def test_sample_plan_places_every_install_within_node_capacity():
    result = planner.plan(SAMPLE, planner.Settings())
    free_cpu, free_mem = result["node"]["cpu_free"], result["node"]["mem_free"]
    placed = [name for pool in result["pools"] for node in pool["nodes"] for name in node["pods"]]
    assert sorted(placed) == sorted(t["name"] for t in result["tenants"])
    assert len(placed) + len(result["stays"]) == result["total"]
    assert all(n["cpu"] <= free_cpu and n["mem"] <= free_mem for p in result["pools"] for n in p["nodes"])
    assert [s["name"] for s in result["stays"]] == ["refinery-east"]


def test_regulated_installs_get_their_own_pool_and_waves():
    result = planner.plan(SAMPLE, planner.Settings())
    regulated = {t["name"] for t in result["tenants"] if t["class"] == "regulated"}
    for pool in result["pools"]:
        for node in pool["nodes"]:
            assert (set(node["pods"]) <= regulated) == (pool["pool"] == "regulated")
    waved = [n for w in result["waves"] for n in w["installs"]]
    assert sorted(waved) == sorted(t["name"] for t in result["tenants"])
    assert result["waves"][0]["installs"] == ["demo-sandbox"]
    assert all(set(w["installs"]) <= regulated or not set(w["installs"]) & regulated for w in result["waves"])


def test_copy_longer_than_the_window_is_flagged_for_early_copy():
    result = planner.plan(SAMPLE, planner.Settings(window_hours=1, copy_mb_s=100))
    assert "grid-turbines" in [n for w in result["waves"] for n in w["precopy"]]


def test_without_a_spare_a_full_single_node_does_not_survive_a_loss():
    result = planner.plan(HEADER + "solo,8,32,2,10,100,standard", planner.Settings(spare_node=False))
    assert result["pools"][0]["survives_one_node_loss"] is False


@pytest.mark.parametrize(
    ("row", "field"),
    [("Bad Name,8,32,1,1,1,standard", "name"), ('a"b,8,32,1,1,1,standard', "name"), ("ok,8,32,nan,1,1,standard", "cpu_p95"),
     ("ok,8,32,1,-1,1,standard", "mem_p95_gib"), ("ok,8,32,1,1,1,secret", "class")],
)
def test_a_wrong_value_is_refused_naming_line_and_field(row, field):
    reply = TestClient(app).post("/api/plan", json={"csv": HEADER + row})
    assert reply.status_code == 422
    assert reply.json()["detail"].startswith(f"line 2, {field}:")


def test_tenant_terraform_caps_the_tenant_at_its_request():
    reply = TestClient(app).post("/api/tenant", json={"csv": SAMPLE, "name": "tablet-press"})
    text = reply.json()["terraform"]
    assert '"requests.cpu"    = "3200m"' in text and '"requests.memory" = "26Gi"' in text
    assert 'pool         = "regulated"' in text
