from fastapi.testclient import TestClient

from dtv import engine, review
from dtv.api import app

client = TestClient(app)
ALL_FAST = {"retention": "text", "ratelimit": "batch", "leads": "release"}
ALL_GATES = {"security", "support", "champions"}


def test_undecided_blockers_push_the_launch():
    v = engine.view({}, set())
    assert v["launch_week"] > v["committed_week"]
    assert not v["go"]
    assert any(m["status"] == "blocked" for m in v["milestones"])


def test_only_the_longest_path_is_critical():
    rows = {m["id"]: m for m in engine.schedule({})}
    assert rows["launch"]["critical"]
    assert rows["security"]["critical"]
    assert not rows["training"]["critical"]


def test_deciding_recovers_the_date_but_caps_use():
    v = engine.view(ALL_FAST, set())
    assert v["launch_week"] == v["committed_week"]
    assert v["value"]["use_cap_percent"] < 100
    assert v["value"]["first_year_spend"] < v["value"]["committed_spend"]


def test_each_blocker_alone_moves_the_launch():
    for blocker in ALL_FAST:
        others = {k: v for k, v in ALL_FAST.items() if k != blocker}
        assert engine.view(others, set())["weeks_late"] > 0, blocker
    slow = engine.view({"retention": "reviewer", "ratelimit": "cache", "leads": "release"}, set())
    assert (slow["weeks_late"], slow["value"]["use_cap_percent"]) == (1, 100)


def test_slip_costs_consumption():
    assert engine.first_year_spend(18, 1.0) < engine.first_year_spend(14, 1.0)


def test_go_needs_date_decisions_and_every_gate():
    assert not engine.view(ALL_FAST, {"security", "support"})["go"]
    v = engine.view(ALL_FAST, ALL_GATES | {"adoption"})
    assert not v["go"]
    assert [g["id"] for g in v["gates"] if not g["met"]] == ["adoption"]
    assert engine.view(ALL_FAST, ALL_GATES | {"pilot-week"})["go"]


def test_unknown_choice_counts_as_undecided():
    assert engine.view({"retention": "nope"}, set())["launch_week"] == engine.view({}, set())["launch_week"]


def test_review_rejects_invented_numbers_and_missing_decisions():
    v = engine.view({}, set())
    good = " ".join(review.facts(v))
    assert review.problem(good, v) == ""
    assert "numbers" in review.problem(good + " Savings will reach 500000.", v)
    assert "launch week" in review.problem("All fine.", v)
    assert review.problem(good.replace("Forecast launch is week 18", "The forecast launch week is 18"), v) == ""
    out = review.draft(v, chat=lambda *a: (f"We are on track for week {v['launch_week']}.", "model"))
    assert out["source"] == "Plain summary written by code"


def test_review_accepts_a_faithful_draft_and_survives_a_dead_model():
    v = engine.view({}, set())
    text = " ".join(review.facts(v))
    assert review.draft(v, chat=lambda *a: (text, "model"))["source"] == "model"

    def dead(*a):
        raise OSError

    assert review.draft(v, chat=dead)["checked"] == "The model did not answer"


def test_api():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    body = client.post("/api/view", json={"choices": ALL_FAST, "met": []}).json()
    assert body["weeks_late"] == 0
    assert client.post("/api/review", json={}).json()["text"]
