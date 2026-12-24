import pytest
from fastapi.testclient import TestClient

from fabricbench import design, poc, sim
from fabricbench.api import app
from fabricbench.design import Requirement

client = TestClient(app)


def test_sizing_is_rail_optimised_and_counts_both_ends():
    plan = design.size(Requirement(gpus=512))
    assert (plan["leaves"], plan["spines"], plan["downlinks_per_leaf"]) == (16, 32, 32)
    assert plan["leaves"] % design.GPUS_PER_SERVER == 0
    assert plan["transceivers"] == 2 * (plan["server_links"] + plan["fabric_links"])


def test_two_tiers_refuse_what_they_cannot_reach():
    with pytest.raises(design.DesignError, match="third tier"):
        design.size(Requirement(gpus=2048, radix=32))


def test_oversubscription_costs_all_to_all_bandwidth():
    flat = design.size(Requirement(gpus=384, oversubscription=1))
    thin = design.size(Requirement(gpus=384, oversubscription=3))
    assert sim.collective(flat, "alltoall", True)["efficiency"] == 1.0
    assert sim.collective(thin, "alltoall", True)["efficiency"] < 0.5


def test_hash_collisions_and_a_failed_uplink():
    plan = design.size(Requirement(gpus=512))
    hashed = sim.collective(plan, "alltoall", False)
    sprayed = sim.collective(plan, "alltoall", True)
    failed = sim.collective(plan, "alltoall", True, failed_links=1)
    assert hashed["efficiency"] < 0.7 < sprayed["efficiency"]
    assert 0.9 < failed["efficiency"] < sprayed["efficiency"]


def test_priority_flow_control_stops_incast_loss():
    req = Requirement()
    assert sim.incast(req, 16, pfc=False, ecn=True)["dropped_mb"] > 0
    lossless = sim.incast(req, 16, pfc=True, ecn=True)
    assert lossless["dropped_mb"] == 0 and lossless["paused_pct"] > 0


@pytest.mark.parametrize("key,sign_off", [("neocloud", True), ("enterprise", False), ("hyperscale", True)])
def test_scenarios(key, sign_off):
    out = poc.run(poc.SCENARIOS[key]["req"])
    assert out["readout"]["sign_off"] is sign_off
    assert bool(out["readout"]["open_items"]) is not sign_off


def test_agreed_criteria_change_the_verdict():
    body = {"criteria": {"failure_min": 0.99}}
    out = client.post("/api/run", json=body).json()
    assert out["readout"]["sign_off"] is False


def test_api_report_config_and_errors():
    assert client.get("/health").json() == {"status": "ok"}
    assert "GPU fabric" in client.get("/").text
    assert "| PASS |" in client.post("/api/report", json={}).text
    config = client.post("/api/config", json={}).json()
    assert len(config["bgp"]["neighbors"]) == 32 and config["qos"]["rdma-class"]["pfc"] is True
    bad = client.post("/api/run", json={"gpus": 2048, "radix": 32})
    assert bad.status_code == 422 and "third tier" in bad.json()["detail"]
