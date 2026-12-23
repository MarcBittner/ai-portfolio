from fastapi.testclient import TestClient

from desk import engine
from desk.main import app

client = TestClient(app)


def by_id(result):
    return {d["id"]: d for d in result["decisions"]}


def test_announced_initiative_with_failed_gates_is_paused_despite_positive_case():
    d = by_id(engine.evaluate(2400, 70, 2))["assistant"]
    assert d["decision"] == "Pause" and d["npv_k"] > 0
    assert "lineage" in d["failed_gates"] and "privacy" in d["failed_gates"]


def test_default_portfolio_has_every_decision_and_stays_in_budget():
    r = engine.evaluate(2400, 70, 2)
    assert {d["decision"] for d in r["decisions"]} == {"Fund", "Pause", "Later", "Stop"}
    assert r["totals"]["spend_k"] <= 2400


def test_nothing_that_depends_on_an_unfunded_platform_is_funded():
    for budget in (0, 500, 900, 1600, 2400, 20000):
        rows = by_id(engine.evaluate(budget, 70, 2))
        for d in rows.values():
            if d["decision"] == "Fund" and d["depends_on"]:
                assert rows[d["depends_on"]]["decision"] == "Fund"


def test_foundation_is_not_stopped_while_it_unlocks_ready_work():
    d = by_id(engine.evaluate(3000, 55, 2))["platform"]
    assert d["npv_k"] < 0 and d["decision"] == "Fund" and d["reason"] == "Funded for the work it unlocks"


def test_lower_confidence_lowers_value_and_inputs_do_not_persist():
    base = engine.evaluate(2400, 70, 2)
    low = engine.evaluate(2400, 30, 2)
    assert by_id(low)["triage"]["npv_k"] < by_id(base)["triage"]["npv_k"]
    assert engine.evaluate(2400, 70, 2) == base


def test_roadmap_starts_dependencies_first_with_two_teams():
    r = engine.evaluate(2400, 70, 2)
    plan = {p["id"]: p for p in r["roadmap"]}
    for d in r["decisions"]:
        if d["decision"] == "Fund" and d["depends_on"]:
            assert plan[d["id"]]["start"] > plan[d["depends_on"]]["end"]
    for q in range(1, 20):
        assert sum(p["start"] <= q <= p["end"] for p in plan.values()) <= engine.TEAMS


def test_delivery_check_flags_the_unused_platform():
    verdicts = {r["name"]: r["verdict"] for r in engine.evaluate(2400, 70, 2)["delivery"]}
    assert verdicts == {
        "Self-service analytics platform": "Stop and redesign",
        "Invoice coding model": "Intervene",
        "Agent knowledge search": "On track",
    }


def test_api_and_memo():
    assert client.get("/health").json() == {"ok": True, "initiatives": 8}
    assert client.get("/").status_code == 200
    assert "Pause: Member chat assistant" in client.get("/api/memo").text
    assert client.get("/api/portfolio?confidence=0").status_code == 422
