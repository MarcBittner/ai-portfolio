import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from upgrader import db, engine, runner
from upgrader.api import app

client = TestClient(app)


def state(env="north"):
    return client.get(f"/api/environments/{env}").json()


def act(action, env="north"):
    return client.post(f"/api/environments/{env}/{action}")


def wait(phase, env="north"):
    for _ in range(200):
        s = state(env)
        if s["phase"] == phase:
            return s
        time.sleep(0.05)
    raise AssertionError(f"still {s['phase']}: {s['error']}")


def test_guided_path_from_stopped_worker_to_cut_over():
    s = state()
    assert s["phase"] == "stopped" and s["serving"] == engine.OLD
    assert 0 < s["batches_done"] < s["batches"]
    assert act("run").status_code == 200
    assert wait("built")["rows_past_checkpoint"] == 0
    refused = act("cut-over")
    assert refused.status_code == 409
    s = state()
    assert s["finding"]["total"] > 0 and s["finding"]["sample"] and s["next"]["action"] == "rebuild"
    assert act("rebuild").status_code == 200
    s = act("cut-over").json()
    assert s["phase"] == "live" and s["serving"] == engine.NEW and s["finding"] is None
    assert act("roll-back").json()["serving"] == engine.OLD


def test_killed_worker_resumes_from_its_checkpoint(monkeypatch):
    monkeypatch.setenv("UPGRADER_BATCH_PAUSE", "0.3")
    start = state()["batches_done"]
    assert act("run").json()["phase"] == "running"
    assert act("run").status_code == 409
    assert act("cut-over").status_code == 409
    while state()["batches_done"] < start + 2:
        time.sleep(0.05)
    killed = act("kill").json()
    assert killed["phase"] == "stopped"
    assert killed["rows_past_checkpoint"] == 0
    assert start + 2 <= killed["batches_done"] < killed["batches"]
    assert act("kill").status_code == 409
    monkeypatch.setenv("UPGRADER_BATCH_PAUSE", "0")
    assert act("run").status_code == 200
    assert wait("built")["batches_done"] == killed["batches"]


def test_second_worker_steps_aside_while_the_first_holds_the_lock():
    with db.product("north") as holder:
        assert engine.claim(holder, "north")
        with db.product("north") as second:
            assert not engine.claim(second, "north")
        assert state()["phase"] == "running"
    assert state()["phase"] == "stopped"


def test_worker_error_is_kept_and_blocks_until_the_customer_restores_access(conn):
    conn.execute("REVOKE SELECT ON north_data.record FROM product_north")
    conn.commit()
    assert subprocess.run(runner.command("north"), check=False).returncode == 1
    s = state()
    assert s["phase"] == "stopped" and "permission denied" in s["error"]
    assert s["next"]["owner"] == "customer"
    assert act("run").status_code == 409
    assert act("fix/read").status_code == 200
    assert act("run").status_code == 200
    wait("built")


@pytest.mark.parametrize("path, status", [("nowhere/run", 404), ("north/explode", 422), ("north/fix/nothing", 422)])
def test_unknown_names_are_refused(path, status):
    assert client.post(f"/api/environments/{path}").status_code == status


def test_reset_restores_the_stopped_upgrade():
    before = state()
    act("run")
    wait("built")
    client.post("/api/reset")
    after = state()
    assert (after["phase"], after["batches_done"]) == ("stopped", before["batches_done"])


def finish_north():
    assert act("run").status_code == 200
    return wait("built")


def test_a_load_after_a_refusal_clears_the_old_count():
    finish_north()
    act("cut-over")
    old = state()["finding"]["total"]
    s = act("load").json()
    assert s["finding"] is None and s["next"]["action"] == "cut-over"
    act("cut-over")
    assert state()["finding"]["total"] > old


def test_new_patients_after_the_last_batch_are_not_reported_as_a_dead_worker():
    assert not state()["completed"]
    s = finish_north()
    while s["phase"] == "built":
        s = act("load").json()
    assert s["phase"] == "stopped" and s["completed"]
    assert finish_north()["batches_done"] == s["batches"]


def test_loads_on_the_live_release_leave_no_unfinished_batch():
    finish_north()
    act("rebuild")
    s = act("cut-over").json()
    before = s["batches"]
    while s["batches"] == before:
        s = act("load").json()
    assert s["phase"] == "live"
    assert (s["batches_done"], s["rows_past_checkpoint"]) == (s["batches"], 0)


def test_no_worker_is_started_when_every_batch_is_built():
    finish_north()
    again = act("run")
    assert again.status_code == 409 and "already built" in again.json()["message"]


def test_a_lost_database_is_reported_without_claiming_what_was_saved(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")
    answer = act("load")
    assert answer.status_code == 424
    assert "Nothing was changed" not in answer.json()["message"]
