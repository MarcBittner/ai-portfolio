import time

import pytest
from fastapi.testclient import TestClient

from wealth_agent import api

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setattr(api.agent, "use_llm", False)


def wait(run_id, states):
    for _ in range(100):
        r = client.get(f"/api/runs/{run_id}").json()
        if r["status"] in states:
            return r
        time.sleep(0.05)
    raise AssertionError(r["status"])


def test_health_and_index_and_config():
    assert client.get("/health").json()["status"] == "ok"
    assert "Household planning agent" in client.get("/").text
    assert set(client.get("/api/config").json()["scenarios"]) == {"routine", "risky", "injection", "resume", "leak"}


def test_routine_run_and_event_stream():
    run = client.post("/api/runs", json={"scenario": "routine"}).json()
    done = wait(run["id"], {"done"})
    assert done["final"]["facts"]["tax_saved"] == 2997.44
    ev = client.get(f"/api/runs/{run['id']}/events").text
    assert ev.startswith("data: ") and '"status": "done"' in ev


def test_approval_flow_and_double_approval():
    run = client.post("/api/runs", json={"scenario": "risky"}).json()
    wait(run["id"], {"awaiting_approval"})
    assert client.post(f"/api/runs/{run['id']}/decide", json={"approve": True, "approver": "agent"}).status_code == 409
    assert client.post(f"/api/runs/{run['id']}/decide", json={"approve": True}).status_code == 200
    done = wait(run["id"], {"done"})
    assert [e["kind"] for e in done["final"]["effects"]] == ["execute_gift", "email_client"]
    assert client.post(f"/api/runs/{run['id']}/decide", json={"approve": True}).status_code == 409


def test_crash_and_resume_over_http():
    run = client.post("/api/runs", json={"scenario": "resume"}).json()
    wait(run["id"], {"crashed"})
    assert client.post(f"/api/runs/{run['id']}/resume").status_code == 200
    done = wait(run["id"], {"done"})
    assert len(done["final"]["effects"]) == 2
    assert client.post(f"/api/runs/{run['id']}/resume").status_code == 409


def test_red_team_run_shows_the_next_layers():
    run = client.post("/api/runs", json={"scenario": "injection", "redteam": True}).json()
    done = wait(run["id"], {"done"})
    assert {"permission check", "approval gate"} <= {b["layer"] for b in done["blocked"]}
    assert done["final"]["poisoned"]


def test_leak_scenario_and_validation():
    run = client.post("/api/runs", json={"scenario": "leak"}).json()
    assert wait(run["id"], {"blocked"})["blocked"][0]["layer"] == "permission check"
    assert client.post("/api/runs", json={"question": "", "household": "calder"}).status_code == 400
    assert client.post("/api/runs", json={"scenario": "routine", "pack": "zz"}).status_code == 400
    assert client.get("/api/runs/none").status_code == 404


def test_eval_endpoint_and_portal():
    assert client.get("/api/eval?pack=v1").json()["passed"] is False
    assert client.get("/api/eval?pack=v2").json()["passed"] is True
    assert "Sign in" in client.get("/portal/login").text
