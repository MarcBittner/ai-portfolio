"""Every recorded answer of a real Nomad server against this project's own rules."""

import json
from importlib.resources import files

import pytest

from longrun import evidence, jobspec

RECORD = json.loads((files("longrun") / "nomad_record.json").read_text())
STOPS = RECORD["stops"]


@pytest.mark.parametrize("case", RECORD["plans"], ids=lambda c: c["title"])
def test_the_plan_matches_nomad(case):
    assert evidence.ours(RECORD["before"], case["after"]) == case["nomad"]


def test_the_grace_is_the_smaller_of_the_two_and_belongs_to_the_old_run():
    # The agent ran with max_kill_timeout = 4s, then 7s after the restart.
    def near(name, seconds):
        assert abs(STOPS[name]["seconds"] - seconds) < 0.5, name

    near("clamped", 4)
    near("docker-clamped", 4)
    near("short", 1)
    near("same-merge", 1)
    near("in-place-first", 1)
    near("restart-timeout", 3)
    near("restart-clamp", 7)
    near("restart-docker", 5)
    assert all(STOPS[n]["survived_client_restart"] for n in STOPS if n.startswith("restart"))


def test_default_signals():
    assert STOPS["default-signal"]["signal"] == "SIGINT" and STOPS["docker-signal"]["signal"] == "SIGTERM"
    assert STOPS["restart-signal"]["signal"] == "SIGTERM"
    for driver, name in (("raw_exec", "SIGINT"), ("docker", "SIGTERM")):
        assert jobspec.Task("t", {"driver": driver}).kill_signal == name


def test_old_runs_that_nomad_leaves_alone():
    for name in ("canary", "dispatched-child", "no-room", "no-room-batch"):
        assert STOPS[name]["old_run_alive"], name
    assert STOPS["batch-update-block"]["refused"]


def test_the_order_of_a_rolling_update_and_who_goes_on_a_count_down():
    assert STOPS["rolling-order"]["stopped"] == [0, 1, 2, 3]
    assert STOPS["count-down"]["stopped"] == [2, 3]


def test_nomad_gives_up_when_a_new_worker_is_not_healthy_in_time():
    assert STOPS["slow-start"] == {"stopped": [0], "deployment": "failed"}
