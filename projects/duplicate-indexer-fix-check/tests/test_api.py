import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dupfix import app as web
from dupfix import record, sets


def running_under(root):
    found = []
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if str(root).encode() in (entry / "cmdline").read_bytes():
                found.append(entry.name)
        except OSError:
            pass
    return found


@pytest.fixture
def api():
    web.SETS = sets.Sets()
    yield lambda: TestClient(web.app)
    web.SETS.close_all()


def wait(client):
    for _ in range(600):
        state = client.get("/api/state").json()
        if not (state["job"] and state["job"]["running"]):
            assert not (state["job"] and state["job"]["error"]), state["job"]
            return state
        time.sleep(0.2)
    raise AssertionError("the run did not end")


def post(client, path, body=None, status=200):
    response = client.post(path, json=body or {})
    assert response.status_code == status, response.text
    return response.json()


def test_health_needs_no_set(api):
    assert api().get("/health").json() == {"status": "ok"}
    assert web.SETS.sets == {}


def test_the_guided_path_and_its_order(api):
    client = api()
    assert len(client.get("/api/state").json()["rows"]) == 6
    assert "cause" in post(client, "/api/tryout", {"rule": "older"}, 409)["detail"]
    assert "Two copies" in post(client, "/api/find")["found"]["cause"]
    post(client, "/api/fix-first", status=409)
    post(client, "/api/tryout", {"rule": "older"})
    unsafe = wait(client)
    assert not unsafe["tryout"]["safe"] and "server 2" in unsafe["tryout"]["verdict"]
    assert "offline" in post(client, "/api/fix-first", status=409)["detail"]
    post(client, "/api/tryout", {"rule": "idle-same-network"})
    assert wait(client)["tryout"]["safe"]
    assert "one server goes before" in post(client, "/api/fix-others", status=409)["detail"]
    post(client, "/api/fix-first")
    assert wait(client)["first_done"]
    post(client, "/api/fix-others")
    assert wait(client)["match"] == {"same": 6, "of": 6}
    post(client, "/api/again")
    assert all(s["recap"]["changed"] == 0 for s in wait(client)["run"]["servers"])
    restart = post(client, "/api/restart")
    wait(client)
    restart = client.get("/api/state").json()["restart"]
    assert len(restart["with_name"]) == 1 and len(restart["without_name"]) == 2


def test_only_the_three_rules_are_accepted(api):
    client = api()
    client.get("/api/state")
    post(client, "/api/tryout", {"rule": "older; rm -rf /"}, 422)


def test_visitors_do_not_see_each_other_and_a_reset_is_a_first_visit(api):
    one, two = api(), api()
    one.get("/api/state")
    two.get("/api/state")
    post(one, "/api/find")
    assert two.get("/api/state").json()["found"] is None
    fresh = post(one, "/api/reset")
    assert fresh["found"] is None and fresh["mode"] == "live" and len(web.SETS.sets) == 2


def test_when_all_sets_are_taken_the_saved_run_is_shown_and_named(api):
    for _ in range(sets.MAX_SETS):
        assert api().get("/api/state").json()["mode"] == "live"
    assert api().get("/api/state").json()["mode"] == "saved"
    page = api().get("/static/app.js").text
    assert "saved run" in page


def test_an_idle_set_ends_and_leaves_no_program_behind(api):
    client = api()
    client.get("/api/state")
    [server_set] = web.SETS.sets.values()
    assert len(running_under(server_set.root)) == 12
    server_set.used -= sets.IDLE_SECONDS + 1
    web.SETS.sweep()
    assert web.SETS.sets == {} and running_under(server_set.root) == [] and not server_set.root.exists()
    post(client, "/api/tryout", {"rule": "older"}, 409)


def test_a_set_nobody_used_gives_its_place_to_a_new_visitor(api):
    waiting = [api() for _ in range(sets.MAX_SETS)]
    for client in waiting:
        client.get("/api/state")
    post(waiting[1], "/api/find")
    for server_set in web.SETS.sets.values():
        server_set.used -= sets.UNTOUCHED_SECONDS + 1
    assert api().get("/api/state").json()["mode"] == "live"
    assert post(waiting[1], "/api/tryout", {"rule": "older"})["mode"] == "live"
    wait(waiting[1])
    assert post(waiting[0], "/api/find")["found"]


def test_the_saved_run_has_every_state_the_page_asks_for():
    saved = json.loads(record.TARGET.read_text())
    assert set(saved) == {"start", "found", "first", "others", "again", "restart", "broken",
                          "tryout:older", "tryout:same-name", "tryout:idle-same-network"}
    assert saved["others"]["match"] == {"same": 6, "of": 6}
    assert saved["broken"]["run"]["broken"]
