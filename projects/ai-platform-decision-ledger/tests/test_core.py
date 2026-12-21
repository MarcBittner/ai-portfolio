import pytest
from fastapi.testclient import TestClient

from ledger.api import app
from ledger.core import SCENARIOS, Capacity, Decision, capacity, evaluate


def dec(name: str, w: float = 0.5) -> Decision:
    return Decision(**{**SCENARIOS[name], "horizon_weight": w})


def test_fast_reversible_path_ships_first():
    r = evaluate(dec("data-pipeline"))
    assert r["fastest"] == "Keep the nightly batch rebuild"
    assert r["tradeoff"] and "reverse" in r["reason"]


def test_irreversible_fast_path_loses_to_durable():
    r = evaluate(dec("model-integration"))
    assert r["fastest"] == "Call vendor SDKs directly"
    assert r["recommended"] == "Internal gateway with routing and fallbacks"


def test_no_tradeoff_when_one_option_dominates():
    d = dec("model-integration")
    d.options[1].scores = {c: 5 for c in d.options[1].scores}
    r = evaluate(d)
    assert not r["tradeoff"] and r["recommended"] == d.options[1].name


def test_score_out_of_range_rejected():
    bad = {**SCENARIOS["data-pipeline"]}
    bad["options"] = [dict(o) for o in bad["options"]]
    bad["options"][0]["scores"] = {**bad["options"][0]["scores"], "scale": 9}
    with pytest.raises(ValueError):
        Decision(**bad)


def test_capacity_spares_meet_slo():
    c = capacity(Capacity(peak_rps=40, tokens_per_request=900, tokens_per_sec_per_replica=2500))
    assert c["replicas_for_load"] == 21
    assert c["slo_met"] and c["availability_with_spares"] >= 0.999
    assert c["horizon"][4]["replicas_needed"] > c["horizon"][0]["replicas_needed"]


def test_error_budget():
    c = capacity(Capacity(peak_rps=1, tokens_per_request=10, tokens_per_sec_per_replica=1000, slo=0.999))
    assert c["error_budget_minutes_per_month"] == 43.2


def test_api_round_trip():
    cl = TestClient(app)
    assert cl.get("/health").status_code == 200
    assert "AI platform decision ledger" in cl.get("/").text
    body = {"decision": {**SCENARIOS["inference-serving"]}, "capacity": {"peak_rps": 10, "tokens_per_request": 500, "tokens_per_sec_per_replica": 2000}}
    r = cl.post("/api/evaluate", json=body)
    assert r.status_code == 200 and r.json()["record"].startswith("# Decision:")
    body["decision"]["options"] = body["decision"]["options"][:1]
    assert cl.post("/api/evaluate", json=body).status_code == 422
