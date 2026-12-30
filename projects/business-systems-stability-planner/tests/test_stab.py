from fastapi.testclient import TestClient

from stab import core
from stab.api import app

client = TestClient(app)


def best(**body):
    return client.post("/api/best", json=body).json()


def test_best_plan_stays_inside_budget_and_teams_and_keeps_order():
    p = best()
    assert not p["problems"] and p["chosen"]
    assert p["cost"] <= core.DEFAULTS["budget"]
    assert p["lost_after"] < p["lost_now"]
    spans = {s["id"]: (s["from"], s["to"]) for s in p["schedule"]}
    for w, (start, _) in spans.items():
        assert all(spans[n][1] < start for n in core.WORK[w][4])
    for q in (1, 2, 3, 4):
        busy = [w for w, (a, b) in core.schedule(p["chosen"], 3).items() if a <= q <= b]
        assert len(busy) <= core.DEFAULTS["teams"]


def test_more_money_never_gives_a_worse_plan():
    assert best(budget=1_200_000)["value_a_year"] >= best(budget=300_000)["value_a_year"]
    assert best(budget=0)["chosen"] == []


def test_a_hand_picked_plan_that_cannot_be_done_says_why():
    p = client.post("/api/plan", json={"work": ["replay"], "budget": 1000}).json()
    assert any("needs" in t for t in p["problems"]) and any("over budget" in t for t in p["problems"])
    assert p["lost_after"] == p["lost_now"]
    assert "cannot be done" in p["note"]


def test_changed_figures_change_the_ranking():
    figures = {"people": 5000, "sev1": 9, "sev2": 0, "failed": 0, "restore": 10}
    assert client.post("/api/plan", json={"systems": {"ledger": figures}}).json()["systems"][0]["id"] == "ledger"


def test_cover_counts_the_empty_hours_across_midnight():
    c = client.post("/api/cover", json={"shifts": {"us": {"start": 22, "hours": 4}}}).json()
    assert c["uncovered"] == 20 and c["longest_gap"] == 20 and c["on"][1] == 1 and c["on"][2] == 0


def test_bad_input_names_the_field():
    r = client.post("/api/plan", json={"work": ["nope"]})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"] == ["body", "work"]
    assert client.post("/api/plan", json={"teams": 0}).json()["detail"][0]["loc"] == ["body", "teams"]


def test_page_is_served():
    assert "Systems stability planner" in client.get("/").text and client.get("/health").json() == {"ok": True}
