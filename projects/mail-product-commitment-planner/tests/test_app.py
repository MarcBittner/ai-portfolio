from fastapi.testclient import TestClient

from planner.api import app
from planner.data import sample
from planner.engine import evaluate

client = TestClient(app)


def rows(plan):
    return {r["id"]: r for r in evaluate(plan)["items"]}


def move_up(plan, key):
    items = plan["items"]
    at = next(n for n, i in enumerate(items) if i["id"] == key)
    items[at - 1], items[at] = items[at], items[at - 1]


def test_sample_quarter_problems():
    result = evaluate(sample())
    assert result["totals"] == {"late": 2, "blocked": 0, "unowned": 2, "ai_not_ready": 1}
    assert "waits for Single sign-on" in rows(sample())["policy"]["problems"][0]


def test_priority_trade():
    plan = sample()
    move_up(plan, "sso")
    after = rows(plan)
    assert after["sso"]["status"] == after["policy"]["status"] == "On time"
    assert after["storage"]["status"] == after["push"]["status"] == "Late"


def test_moving_a_dependency_out_blocks_what_needs_it():
    plan = sample()
    plan["items"][0]["deferred"] = True
    assert rows(plan)["push"]["status"] == "Blocked"


def test_dependency_cycle_is_reported():
    plan = sample()
    plan["items"][1]["needs"] = ["policy"]
    assert rows(plan)["policy"]["status"] == "Blocked"


def test_optimistic_unplanned_share_is_challenged():
    plan = sample()
    plan["teams"][2]["unplanned"] = 20
    assert "Hosted services plans 20% unplanned work" in evaluate(plan)["update"]


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Can we keep what we promised" in client.get("/").text
    plan = client.get("/api/sample").json()["plan"]
    assert client.post("/api/evaluate", json=plan).json()["totals"]["late"] == 2
    plan["items"][0]["needs"] = ["nope"]
    assert client.post("/api/evaluate", json=plan).status_code == 422
