from fastapi.testclient import TestClient

from sequencer import engine
from sequencer.api import app
from sequencer.data import BY_ID, INITIATIVES

c = TestClient(app)


def post(**kw):
    return c.post("/api/plan", json=kw).json()


def test_dependencies_people_and_budget_are_never_broken():
    for budget in (300, 900, 1800):
        for team in (1, 4, 10):
            p = engine.plan(budget, team, 1, 6, set())
            end = {i["id"]: i["end"] for i in p["placed"]}
            for i in p["placed"]:
                assert all(end[d] < i["start"] for d in i["needs"])
            assert all(s <= budget for s in p["spend_by_year"])
            assert all(b <= cap + 1e-6 for b, cap in zip(p["busy"], p["capacity"], strict=True))
            assert len(p["placed"]) + len(p["deferred"]) == len(INITIATIVES)


def test_money_and_people_decide_whether_the_date_holds():
    rich = post(budget_k=1800, team=10, assessment_q=8)
    poor = post(budget_k=300, team=2, hires_per_year=0, assessment_q=4)
    assert rich["ready"] and rich["late_for_assessment"] == []
    assert not poor["ready"] and poor["deferred"]
    assert rich["gaps_closed_by_assessment"] > poor["gaps_closed_by_assessment"]
    assert "does not hold" in poor["brief"] and "date holds" in rich["brief"]


def test_taking_a_project_out_defers_what_depends_on_it():
    p = post(dropped=["gcc"])
    waiting = {i["id"] for i in p["deferred"]}
    assert {"sp", "bc", "kit"} <= waiting and "gcc" in p["late_for_assessment"]
    assert [i["id"] for i in p["dropped"]] == ["gcc"]


def test_bad_limits_are_refused():
    r = c.post("/api/plan", json={"team": 0})
    assert r.status_code == 422 and "team" in r.text
    assert c.get("/").status_code == 200 and c.get("/health").json() == {"ok": True}
    assert set(BY_ID) == {i["id"] for i in INITIATIVES}
