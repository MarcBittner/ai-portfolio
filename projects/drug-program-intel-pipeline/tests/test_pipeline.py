import time

import pytest
from fastapi.testclient import TestClient

from drugintel import pipeline
from drugintel.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    pipeline.reset()


def run(batch):
    run_id = client.post(f"/api/runs/{batch}").json()["run_id"]
    for _ in range(100):
        state = client.get("/api/state").json()
        mine = next(r for r in state["runs"] if r["id"] == run_id)
        # The publish step is logged after the run's status commits.
        if mine["status"] != "running" and mine["steps"][-1]["name"] == "Publish":
            return mine, state
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def program(state, name):
    return next(p for p in state["programs"] if p["name"] == name)


def test_weekly_feed_merges_renames_and_new_owner():
    before = client.get("/api/state").json()
    assert program(before, "QBX-210")["sponsor"] == "Quillon Bio"
    result, state = run("weekly")
    assert result["status"] == "published"
    renamed = program(state, "vexaglutide")
    assert renamed["aliases"] == ["QBX-210"] and renamed["sponsor"] == "Northvale Therapeutics"
    assert renamed["phase"] == 2 and len(renamed["documents"]) == 2
    assert program(state, "tesupatide")["phase"] == 4
    assert [d["title"] for d in state["set_aside"]] == ["Sector outlook"]
    assert any("now called vexaglutide" in c for c in result["changes"])
    assert len(client.get(f"/api/programs/{renamed['id']}/sources").json()) == 2


def test_running_the_same_feed_twice_changes_nothing():
    _, first = run("weekly")
    result, second = run("weekly")
    assert result["status"] == "published" and result["changes"] == []
    assert [p["name"] for p in first["programs"]] == [p["name"] for p in second["programs"]]
    assert len(second["set_aside"]) == 1


def test_broken_feed_is_held_back():
    before = client.get("/api/state").json()["programs"]
    result, state = run("broken")
    assert result["status"] == "blocked"
    assert [c["name"] for c in result["checks"] if not c["ok"]] == ["Readable records"]
    assert [p["name"] for p in state["programs"]] == [p["name"] for p in before] and not state["set_aside"]


def test_briefing_and_unknown_ids():
    out = client.post("/api/projects/obesity/briefing").json()
    assert "tesupatide from Harrowgate Pharma is furthest along" in out["text"]
    assert client.post("/api/projects/none/briefing").status_code == 404
    assert client.post("/api/runs/none").status_code == 404
    assert client.get("/api/programs/0/sources").status_code == 404
