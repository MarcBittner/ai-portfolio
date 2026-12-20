import pytest
from fastapi.testclient import TestClient

from llmops_desk import cost, evals, reliability
from llmops_desk.api import app

client = TestClient(app)


def test_spike_without_degradation_misses_budget_and_with_it_meets():
    assert reliability.simulate("spike")["within_budget_pct"] < 20
    assert reliability.simulate("spike-degraded")["within_budget_pct"] >= 95


def test_provider_outage_fails_over_and_stays_in_budget():
    out = reliability.simulate("provider-down")
    assert out["modes"]["failover"] > 100
    assert out["within_budget_pct"] >= 95


@pytest.mark.parametrize("reply,ok", [('{"answer":"a","sources":["x"],"confidence":0.9}', True), ('{"answer":"a","sources":[', False),
                                      ('{"answer":"a","sources":"x","confidence":1}', False), ('{"answer":"a"}', False)])
def test_structured_output_validation(reply, ok):
    assert reliability.valid(reply) is ok


def test_gate_passes_router_and_blocks_aggressive_routing():
    assert evals.gate("router-v2")["gate"] == "PASS"
    bad = evals.gate("router-aggressive")
    assert bad["gate"] == "FAIL"
    assert not bad["checks"][0]["pass"]


def test_calibration_reduces_error():
    g = evals.gate("router-v2")
    assert g["ece_calibrated"] < g["ece_raw"]


def test_online_readout_flags_a_regression():
    assert evals.online("router-aggressive")["significant_drop"] is True


def test_routing_cache_and_batching_cut_cost():
    plain = cost.attribution("baseline", False, False)["usd_per_month"]
    tuned = cost.attribution("router-v2", True, True)["usd_per_month"]
    assert tuned < plain * 0.5


def test_selfhost_breakeven_flips_the_verdict():
    low = cost.selfhost(monthly_mtok=300)
    high = cost.selfhost(monthly_mtok=1500)
    assert low["verdict"].startswith("stay") and high["verdict"].startswith("self-hosting")
    assert high["overflow_to_api_mtok"] == 0
    assert cost.selfhost(monthly_mtok=6000)["overflow_to_api_mtok"] > 0


def test_api():
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert client.get("/api/reliability/nope").status_code == 404
    assert client.get("/api/eval/router-v2").json()["gate"] == "PASS"
    assert client.get("/api/selfhost?utilisation=0").status_code == 422
