from tidd import council, evaluation, planner


def tenants(p):
    return {t["id"]: t for t in p["tenants"]}


def test_routed_plan_is_cheaper_and_every_step_is_served():
    p = planner.plan()
    assert p["total"] < planner.baseline_total()
    assert all(s["option"] and not s["problems"] for t in p["tenants"] for s in t["steps"])


def test_eu_tenant_never_routes_to_us_only_model():
    bank = tenants(planner.plan())["bank"]
    assert all("eu" in planner.BY_ID[s["option"]]["regions"] for s in bank["steps"])


def test_limit_contains_a_spike():
    base, held, open_ = planner.plan(), planner.plan({"travel": 8}), planner.plan({"travel": 8}, limits_on=False)
    assert tenants(held)["travel"]["admitted_tps"] == 60
    assert tenants(held)["travel"]["rejected_tps"] > 0
    assert tenants(held)["bank"]["rejected_tps"] == 0
    assert open_["replicas"] > held["replicas"] >= base["replicas"]


def test_blocked_proposal_cannot_be_approved():
    r = council.review("cpu-doc")
    try:
        council.record(r, "approved", "reviewer", "we really want the saving", 1)
    except ValueError as e:
        assert "required standard" in str(e)
    else:
        raise AssertionError("approval should be refused")
    assert council.record(r, "rejected", "reviewer", "", 1)["number"] == "ADR-001"


def test_eval_gate():
    assert evaluation.evaluate()["gate"]
