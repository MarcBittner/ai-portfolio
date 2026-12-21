import pytest
from fastapi.testclient import TestClient

from review.api import app
from review.core import SCENARIOS, Capacity, Decision, capacity, evaluate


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
    assert "Platform architecture review" in cl.get("/").text
    body = {"decision": {**SCENARIOS["inference-serving"]}, "capacity": {"peak_rps": 10, "tokens_per_request": 500, "tokens_per_sec_per_replica": 2000}}
    r = cl.post("/api/evaluate", json=body)
    assert r.status_code == 200 and r.json()["record"].startswith("# Decision:")
    body["decision"]["options"] = body["decision"]["options"][:1]
    assert cl.post("/api/evaluate", json=body).status_code == 422


def test_build_vs_buy_prefers_reversible_open_source_over_irreversible_buy():
    r = evaluate(dec("build-vs-buy-ml"))
    assert r["fastest"] == "Buy a managed ML platform"
    assert r["recommended"] == "Adopt open-source registry and serving, run it ourselves"


def test_lifecycle_gate_holds_when_phi_redaction_missing():
    from review.lifecycle import SAMPLES, Candidate, gate

    assert gate(Candidate(**SAMPLES["ready"]))["verdict"] == "promote"
    held = gate(Candidate(**SAMPLES["held"]))
    assert held["verdict"] == "hold" and "redacted" in held["reason"]


def test_lifecycle_eval_below_threshold_blocks_even_with_all_checks():
    from review.lifecycle import SAMPLES, Candidate, gate

    c = Candidate(**{**SAMPLES["ready"], "eval_score": 0.5})
    assert gate(c)["verdict"] == "hold"


def test_standards_shared_gaps_become_platform_advice():
    from review.standards import SERVICES, Fleet, conformance

    r = conformance(Fleet(services=[{"name": n, **v} for n, v in SERVICES.items()]))
    assert r["services"][0]["name"] == "family-portal"
    assert any("idempotency" in a.lower() or "Write endpoints" in a for a in r["advice"])
    assert set(r["by_product_line"]) == {"Clinical", "Procurement", "Engagement"}


def test_new_endpoints():
    cl = TestClient(app)
    assert cl.get("/api/samples").status_code == 200
    assert cl.post("/api/lifecycle", json={"model": "m", "checks": {}, "eval_score": 0.9}).json()["verdict"] == "hold"
    assert cl.post("/api/standards", json={"services": []}).status_code == 422
