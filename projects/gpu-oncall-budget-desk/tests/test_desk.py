import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from gpudesk import core
from gpudesk.app import Handler

BASE = {"nodes": 64, "spares": 4, "target": 99.9, "job_nodes": 56, "checkpoint_age": 12}


def run(key, **over):
    return core.analyze(core.SCENARIOS[key]["log"], {**BASE, **over})


@pytest.mark.parametrize("key,decision,cause,action", [
    ("gpu", "page", "hardware", "swap"),
    ("fabric", "page", "fabric", "cordon_leaf"),
    ("storage", "page", "storage", "stagger"),
    ("blip", "none", "recovered", "watch"),
])
def test_each_sample_gets_its_decision(key, decision, cause, action):
    r = run(key)
    assert (r["decision"], r["cause"]["id"], r["action"]) == (decision, cause, action)


def test_the_right_action_stops_the_burn_and_a_wrong_one_is_refused():
    r = run("fabric")
    assert core.try_action(r, "cordon_leaf")["allowed"]
    refused = core.try_action(r, "swap")
    assert not refused["allowed"] and "leaf-3" in refused["why"]
    assert core.try_action(run("gpu"), "swap")["burn_after"] == 0


def test_short_of_spares_leaves_part_of_the_burn():
    r = core.try_action(run("gpu", spares=1), "swap")
    assert r["left_broken"] == 2 and r["burn_after"] > 0


def test_old_checkpoint_comes_before_the_drain():
    steps = core.try_action(run("gpu", checkpoint_age=55), "swap")["steps"]
    assert "checkpoint" in steps[0].lower() and "drain" in " ".join(steps[1:]).lower()


def test_more_spares_lower_the_chance_of_running_short():
    few, many = run("gpu", spares=1)["capacity"], run("gpu", spares=8)["capacity"]
    assert few["short_chance"] > many["short_chance"]
    assert run("gpu")["capacity"]["spares_for_99"] >= 1


@pytest.mark.parametrize("log", ["", "nonsense", "-5 a b WHAT", "5 gpu-01 leaf-1 XID79", "-5 g l XID79 extra"])
def test_bad_log_is_refused_with_the_line(log):
    with pytest.raises(core.BadInput):
        core.analyze(log, BASE)


@pytest.mark.parametrize("over", [{"target": 100}, {"nodes": 0}, {"spares": -1}, {"nodes": "x"},
                                  {"target": float("nan")}, {"nodes": 1}])
def test_bad_settings_are_refused(over):
    with pytest.raises(core.BadInput):
        run("gpu", **over)


def test_http_analyze_and_errors():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        body = json.dumps({"log": core.SCENARIOS["gpu"]["log"], "action": "swap", **BASE}).encode()
        got = json.load(urllib.request.urlopen(url + "/api/analyze", body, timeout=5))
        assert got["tried"]["allowed"] and "Postmortem" in got["postmortem"]
        assert b"made up" in urllib.request.urlopen(url + "/", timeout=5).read()
        assert urllib.request.urlopen(url + "/health", timeout=5).status == 200
        for bad in (b"[]", b"{", b'{"log": 5}'):
            with pytest.raises(urllib.error.HTTPError) as err:
                urllib.request.urlopen(url + "/api/analyze", bad, timeout=5)
            assert err.value.code == 400
    finally:
        server.shutdown()
