from fastapi.testclient import TestClient

from ctxbench import core, data
from ctxbench.api import app

client = TestClient(app)


def example(case_id):
    return next(c for c in client.get("/api/cases").json() if c["id"] == case_id)


def compare(case_id, budget):
    c = example(case_id)
    r = client.post("/api/run", json={"session": c["session"], "facts": c["facts"], "budget": budget})
    assert r.status_code == 200, r.text
    return {x["key"]: x for x in r.json()["results"]}


def test_cutting_old_turns_loses_the_early_rule_and_notes_keep_it():
    got = compare("booking", 600)
    assert "never change the database schema" in got["keep_recent"]["lost"]
    assert got["structured_notes"]["passed"]


def test_notes_miss_a_wish_said_in_passing():
    assert "plain CSS modules" in compare("preference", 600)["structured_notes"]["lost"]


def test_every_context_fits_the_budget():
    for case in data.CASES:
        for budget in (100, 600, 2000):
            for r in core.score(case["turns"], case["facts"], budget, 3.0):
                assert r["tokens"] <= budget, (case["id"], r["key"], budget)


def test_every_listed_fact_is_in_its_full_history():
    for c in data.CASES:
        history = core.norm("\n".join(core.line(t) for t in c["turns"]))
        assert all(core.norm(f) in history for f in c["facts"]), c["id"]


def test_needed_budget_passes_from_there_up():
    for row in client.post("/api/suite", json={}).json():
        for case, detail in zip(data.CASES, row["detail"], strict=True):
            for budget in (detail["needs"], detail["needs"] + 50, detail["needs"] + 500):
                got = {r["key"]: r for r in core.score(case["turns"], case["facts"], budget, 3.0)}
                assert got[row["key"]]["passed"], (row["key"], case["id"], budget)


def test_wrong_input_names_the_field():
    bad = [({"session": "hello", "facts": ["x"]}, "session"), ({"session": "user: hi", "facts": ["absent"]}, "facts")]
    for body, field in bad:
        r = client.post("/api/run", json=body)
        assert r.status_code == 422 and r.json()["detail"].startswith(field)


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "No model is called" in client.get("/").text
