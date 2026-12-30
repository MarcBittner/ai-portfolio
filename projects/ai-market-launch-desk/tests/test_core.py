from fastapi.testclient import TestClient

from marketdesk import core
from marketdesk.api import app

client = TestClient(app)
GOOD = {"topic": "open-code", "question": "Will an open-weight model take the top score on Harbor Code before April 1?",
        "source": "Harbor Code public leaderboard", "cutoff": "2027-03-31 23:59 ET",
        "choices": {"tie": "no", "rescore": "frozen", "offline": "archive"}}


def check(**change):
    return client.post("/api/check", json={**GOOD, **change}).json()


def test_clean_rules_get_a_plan_and_posts():
    r = check()
    assert r["ready"] and r["plan"]["traders"] > 0 and "Harbor Code public leaderboard" in r["posts"]["forum"]


def test_disputable_rules_get_no_plan():
    for change in ({"question": "Will a major lab reach AGI?"}, {"source": ""}, {"cutoff": "2027-03-31"}, {"choices": {}}):
        r = check(**change)
        assert r["findings"] and r["plan"] is None and r["posts"] is None, change


def test_the_choice_decides_the_awkward_case():
    tie = lambda v: check(choices={**GOOD["choices"], "tie": v})["cases"][0]["answer"]
    assert (tie("yes"), tie("no"), tie("")) == ("YES", "NO", "UNDECIDED")


def test_plan_stays_inside_the_budget_and_buys_the_most_traders():
    for budget in (0, 500, 1500, 2400, 20000):
        assert core.plan(budget)["spend"] <= budget
    assert core.plan(0)["traders"] == 70
    assert core.plan(2400)["traders"] == 70 + 235


def test_listed_topics_come_last():
    assert core.rank({"volume": 1, "growth": 1, "clear": 1, "near": 1})[-1]["listed"]
