from fastapi.testclient import TestClient

from fundplan.api import app
from fundplan.data import BUDGET, LIMIT, PROJECTS
from fundplan.plan import BY_ID, PROPOSED, chain, run

client = TestClient(app)


def risks(r):
    return {x["id"]: x for x in r["risks"]}


def test_cutting_a_fifth_drops_a_project_and_sends_a_risk_up():
    full, cut = run(BUDGET), run(BUDGET * 4 // 5)
    assert set(full["funded"]) - set(cut["funded"]) == {"split"}
    assert cut["left"]["mean"] > full["left"]["mean"]
    assert not risks(full)["mgmt"]["to_vp"] and risks(cut)["mgmt"]["to_vp"]
    assert all(x["to_vp"] == (x["left"] > LIMIT) for x in cut["risks"])


def test_forcing_a_project_in_pushes_another_out():
    order = chain("watch", []) + [p for p in PROPOSED if p not in chain("watch", [])]
    full, forced = run(BUDGET), run(BUDGET, order)
    assert "watch" in forced["funded"] and "watch" not in full["funded"]
    assert set(full["funded"]) - set(forced["funded"])


def test_no_year_overspends_and_nothing_runs_before_what_it_needs():
    for budget in (0, 300_000, BUDGET, 20_000_000):
        r = run(budget)
        done = []
        for year in r["years"]:
            assert year["spent"] <= budget and year["staff"] <= 4
            for pid in year["projects"]:
                assert all(n in done for n in BY_ID[pid]["needs"])
                done.append(pid)
        assert len(done) + len(r["out"]) == len(PROJECTS)
        assert all(o["why"] for o in r["out"])


def test_same_choice_same_numbers_and_more_money_never_adds_risk():
    assert run(BUDGET) == run(BUDGET)
    means = [run(b)["left"]["mean"] for b in (0, 500_000, BUDGET, 20_000_000)]
    assert means == sorted(means, reverse=True)
    assert run(0)["left"] == run(0)["today"]


def test_bad_input_is_refused():
    assert client.post("/api/plan", json={"budget": -1}).status_code == 422
    assert client.post("/api/plan", json={"budget": 10**12}).status_code == 422
    assert client.post("/api/plan", json={"budget": 1, "leave_out": ["x"]}).status_code == 422
    early = ["split"] + [p for p in PROPOSED if p != "split"]
    assert client.post("/api/plan", json={"budget": 1, "order": early}).status_code == 422


def test_the_page_and_the_plan_answer():
    assert client.get("/").status_code == 200
    assert client.get("/data.py").status_code == 404
    body = client.post("/api/plan", json={"budget": BUDGET, "leave_out": ["backups"]}).json()
    assert "backups" not in body["funded"]
