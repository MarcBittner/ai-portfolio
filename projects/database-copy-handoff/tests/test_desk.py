import pytest
from fastapi.testclient import TestClient

from copydesk.desk import run
from copydesk.main import app

client = TestClient(app)
ALL = ["jobs", "outbox", "settings", "mask", "users"]


def copy(**kw):
    body = {"source": "Production", "target": "UAT", "now": "19:10", "prepared": ["sessions", "backup"],
            "copied": True, "applied": [], **kw}
    return client.post("/api/copy", json=body)


def blocked(state):
    return {c["id"] for c in state["before"] if not c["ok"]}


def test_a_copy_runs_every_fix_and_is_handed_over():
    d = copy().json()
    assert d["copied"] and not d["ready"]
    assert {c["id"]: c["count"] for c in d["after"]} == {
        "rows": 0, "users": 2, "settings": 4, "jobs": 2, "outbox": 12, "mask": 12}
    d = copy(applied=ALL).json()
    assert d["ready"] and d["start"]["level"] == "ok"
    assert "ready for customer handoff" in d["note"]


@pytest.mark.parametrize("left", ALL)
def test_each_fix_is_needed(left):
    d = copy(applied=[f for f in ALL if f != left]).json()
    assert not d["ready"] and [c["id"] for c in d["after"] if not c["ok"]] == [left]
    assert "NOT ready" in d["note"]


def test_the_first_request_is_refused_before_anything_is_copied():
    d = client.post("/api/copy", json={"copied": True}).json()
    assert not d["copied"] and blocked(d) == {"ticket", "version", "space", "backup"}


@pytest.mark.parametrize("kw,key", [({"target": "Production"}, "direction"), ({"now": "21:01"}, "window"),
                                    ({"prepared": ["backup"]}, "sessions"), ({"prepared": ["sessions"]}, "backup")])
def test_each_block_stops_the_copy(kw, key):
    d = copy(**kw).json()
    assert key in blocked(d) and not d["copied"] and "RESTORE" not in str(d["scripts"])


def test_starting_too_early_says_what_would_happen():
    start = copy(applied=["users"]).json()["start"]
    assert start["level"] == "harm" and "12 payment reminders" in start["text"]
    assert copy().json()["start"]["level"] == "stops"


@pytest.mark.parametrize("kw", [{"now": "7pm"}, {"target": "Moon"}, {"applied": ["drop"]}, {"extra": 1}])
def test_wrong_input_is_named(kw):
    r = copy(**kw)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_pasted_settings_lose_their_credentials():
    text = "Queue=amqp://svc:hunter2@rabbit-prod-01\nDb=Server=sql-uat-01;Password=Zq7lantern;\nName=product"
    d = client.post("/api/settings", json={"text": text}).json()
    assert d["removed"] == 2 and d["production"] == 1
    assert "hunter2" not in str(d) and "Zq7lantern" not in str(d)
    assert client.post("/api/settings", json={"text": "x" * 200_000}).status_code == 413


def test_scripts_are_offered_and_the_page_answers():
    d = run("Production", "UAT", "19:10", ["sessions", "backup"], True, [])
    assert "COPY_ONLY" in d["scripts"]["Backup and restore (T-SQL)"]
    assert "Invoke-Sqlcmd" in d["scripts"]["PowerShell check"]
    assert client.get("/health").json() == {"ok": True} and "<title>" in client.get("/").text
