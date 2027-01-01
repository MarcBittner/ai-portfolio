import time

import pytest
from fastapi.testclient import TestClient

from rollout import api, lab

A = {"X-Visitor": "visitor-aaaaaaaa"}
B = {"X-Visitor": "visitor-bbbbbbbb"}
PLAN = {"fault": "orders", "batch": 2, "drain": 5, "watch": 6, "limit": 5}


@pytest.fixture
def client():
    api.visitors.clear()
    api.runs.clear()
    return TestClient(api.app)


def finish(client, headers, run_id):
    end = time.monotonic() + 200
    while time.monotonic() < end:
        body = client.get(f"/api/run/{run_id}", headers=headers).json()
        if body["done"]:
            return body
        time.sleep(0.5)
    raise AssertionError("run did not end")


def test_health_and_first_page(client):
    assert client.get("/health").status_code == 200
    assert "Roll out" in client.get("/").text
    state = client.get("/api/state", headers=A).json()
    assert [b["version"] for b in state["boxes"]] == ["2.3"] * 8 and state["last"] is None


def test_only_values_from_the_lists_are_accepted(client):
    for change in ({"fault": "rm -rf"}, {"batch": 8}, {"drain": 99}, {"watch": 7}, {"limit": 2}):
        assert client.post("/api/rollout", json={**PLAN, **change}, headers=A).status_code == 422
    assert client.post("/api/rollout", json=PLAN, headers={"X-Visitor": "x"}).status_code == 422


def test_one_run_at_a_time_and_visitors_do_not_see_each_other(client):
    started = client.post("/api/rollout", json=PLAN, headers=A)
    assert started.status_code == 200
    run_id = started.json()["run"]
    assert client.post("/api/rollout", json=PLAN, headers=B).status_code == 409
    assert client.post("/api/reset", headers=A).status_code == 409
    assert client.get(f"/api/run/{run_id}", headers=B).status_code == 404
    done = finish(client, A, run_id)
    assert done["result"]["verdict"]["headline"].startswith("No. Stopped at batch 1 of 4")
    assert client.get("/api/state", headers=A).json()["last"] is not None
    assert client.get("/api/state", headers=B).json()["last"] is None
    client.post("/api/reset", headers=A)
    assert client.get("/api/state", headers=A).json()["last"] is None


def test_compare_puts_all_at_once_beside_the_plan(client):
    run_id = client.post("/api/compare", json={**PLAN, "fault": "none", "batch": 4}, headers=A).json()["run"]
    compare = finish(client, A, run_id)["compare"]
    assert compare["all_at_once"]["failed"] > compare["plan"]["failed"] == 0
    assert "nowhere to go" in compare["all_at_once"]["verdict"]["detail"]


def test_a_run_over_the_time_limit_is_stopped_and_put_back(client, monkeypatch):
    monkeypatch.setattr(lab, "TIME_LIMIT", 6)
    run_id = client.post("/api/rollout", json={**PLAN, "fault": "none"}, headers=A).json()["run"]
    done = finish(client, A, run_id)
    assert "time limit" in done["result"]["verdict"]["headline"]
    assert [b["version"] for b in done["boxes"]] == ["2.3"] * 8
