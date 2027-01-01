import time

import pytest
from fastapi.testclient import TestClient

from refundrun.api import create_app

BODY = {"context": "needed", "criteria": ["amount", "limit", "reason"]}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("REFUNDRUN_PACE", "0.05")
    return create_app(data=tmp_path / "data", web=tmp_path / "none")


def wait(client, status="finished"):
    for _ in range(300):
        run = client.get("/api/state").json()["run"]
        if run and run["status"] == status:
            return run
        time.sleep(0.1)
    raise AssertionError("the run did not get there")


def test_stop_resume_reset_and_two_visitors(app):
    one, two = TestClient(app), TestClient(app)
    assert one.get("/health").json() == {"ok": True}
    assert one.get("/api/state").json() == {"run": None, "history": []}
    assert one.post("/api/stop").status_code == 409
    assert one.post("/api/run", json=BODY).status_code == 200
    assert one.post("/api/run", json=BODY).status_code == 409
    time.sleep(0.8)
    stopped = one.post("/api/stop").json()["run"]
    assert stopped["status"] == "stopped" and 0 < stopped["calls"] < 48
    assert two.get("/api/state").json()["run"] is None
    assert one.post("/api/resume").status_code == 200
    run = wait(one)
    assert (run["right"], run["total"], run["stops"], run["calls"]) == (12, 12, 1, 48)
    assert run["payments"] == 3
    assert one.post("/api/resume").status_code == 409
    assert one.post("/api/reset").json() == {"run": None, "history": []}


def test_only_the_listed_settings_are_accepted(app):
    client = TestClient(app)
    assert client.post("/api/run", json={"context": "all", "criteria": []}).status_code == 422
    assert client.post("/api/run", json={"context": "needed", "criteria": ["x"]}).status_code == 422
    assert client.get("/api/setup").json()["cli_tokens"] > 0


def test_the_next_run_starts_as_soon_as_the_last_one_shows_as_finished(app, monkeypatch):
    # A long pause makes the worker still alive when its run already reads as finished.
    monkeypatch.setenv("REFUNDRUN_PACE", "0.05")
    client = TestClient(app)
    for _ in range(3):
        assert client.post("/api/run", json=BODY).status_code == 200
        wait(client)
