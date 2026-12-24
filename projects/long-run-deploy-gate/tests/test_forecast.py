"""Cases worked out by hand from the sample. The arithmetic is in the comments."""

from datetime import datetime, timedelta
from importlib.resources import files

import pytest

from longrun import forecast, jobspec

SAMPLE = files("longrun") / "sample"
RUNNING, MERGED, CLUSTER = (
    (SAMPLE / name).read_text() for name in ("running.nomad.hcl", "merged.nomad.hcl", "cluster.yaml"))
CLEARED = MERGED.replace("    count = 5\n", '    count = 5\n    constraint {\n      attribute = "${meta.cleared}"\n'
                         '      value     = "yes"\n    }\n')


def check(running=RUNNING, merged=MERGED, cluster=CLUSTER, ship_at=None):
    return forecast.check(running, merged, cluster, ship_at)


def way(result, name):
    return next(w for w in result["ways"] if w["id"] == name)


def run(result, name, index):
    return next(r for r in way(result, name)["runs"] if r["index"] == index)


def hms(hours=0, minutes=0, secs=0):
    return timedelta(hours=hours, minutes=minutes, seconds=secs).total_seconds()


def at(text):
    return datetime.fromisoformat(text)


def test_shipping_now_loses_everything_since_the_last_checkpoint():
    # Rolling, one at a time: 30s grace + 6m start up + 10s healthy = 6m40s between kills.
    got = check()
    expected = {
        0: hms(1, 30),        # killed 16:10:00, last checkpoint 14:40 (06:40 + 2 x 4h)
        1: hms(16, 26, 40),   # killed 16:16:40, saves nothing on the way, started 23:50
        2: hms(3, 13, 20),    # killed 16:23:20, first checkpoint would be 17:10, started 13:10
        3: hms(0, 35),        # killed 16:30:00, started 15:55
        4: hms(3, 36, 40),    # killed 16:36:40, last checkpoint 13:00
    }
    assert {i: run(got, "now", i)["lost"] for i in expected} == expected
    assert way(got, "now")["lost"] == hms(25, 21, 40)
    assert way(got, "now")["lost_gpu"] == 2 * hms(25, 21, 40)


def test_the_grace_is_clamped_by_the_client_and_the_merge_cannot_raise_it():
    first = run(check(), "now", 0)
    assert first["grace"] == 30 and first["cause"] == "too-short"
    # The merge says 10m, but this process was started with 30s.
    long_running = RUNNING.replace('"30s"', '"10m"')
    clamped = run(check(running=long_running), "now", 0)
    assert clamped["grace"] == 30 and clamped["cause"] == "clamped"
    raised = CLUSTER.replace("cleared: true,", "cleared: true, max_kill_timeout: 10m,")
    saved = run(check(running=long_running, cluster=raised), "now", 0)
    assert saved["grace"] == 600 and saved["saved"] and saved["lost"] == 0


def test_the_floor_waits_for_what_has_to_run_again():
    got = check()
    # 17:50 + 30s + 6m + 16h26m40s = 10:23:10, EDM 1 wanted it at 20:00.
    assert at(run(got, "now", 1)["new_end"]) == datetime(2026, 3, 13, 10, 23, 10)
    assert run(got, "now", 1)["late"] == hms(14, 23, 10)
    # 02:30 + 6m30s + 3h36m40s = 06:13:10, Mill 5 wanted it at 04:00.
    assert run(got, "now", 4)["late"] == hms(2, 13, 10)
    assert [r["index"] for r in way(got, "now")["runs"] if r["late"]] == [1, 4]


def test_a_controlled_part_may_not_reach_an_uncleared_node():
    got = check()
    assert got["verdict"]["level"] == "stop"
    # cloud-gpu-b is full today. It still counts, because its training job will end one day.
    assert {(x["index"], x["node"]) for x in got["leaks"]} == {
        (i, node) for i in (2, 4) for node in ("cloud-gpu-a", "cloud-gpu-b")}
    assert not any(w["ok"] for w in got["ways"])
    fixed = check(merged=got["fix"]["text"])
    assert fixed["leaks"] == [] and fixed["fix"] is None and fixed["verdict"]["level"] == "hold"


def test_saving_first_costs_nothing():
    got = check(merged=CLEARED)
    first = way(got, "save-first")
    # Longest save 4m30s, doubled and rounded up to whole minutes.
    assert first["grace"] == 540 and got["recommended"] == "save-first"
    assert first["lost"] == 0 and first["ok"] and all(r["saved"] for r in first["runs"])
    assert at(first["starts_at"]) == datetime(2026, 3, 12, 16, 30)
    # Second kill: 16:30 + 3m40s save + 6m + 10s = 16:39:50.
    assert at(run(got, "save-first", 1)["stops_at"]) == datetime(2026, 3, 12, 16, 39, 50)
    # 17:50 + 3m10s + 6m
    assert at(run(got, "save-first", 1)["new_end"]) == datetime(2026, 3, 12, 17, 59, 10)


def test_the_step_one_file_changes_nothing_that_replaces_a_run():
    first = way(check(merged=CLEARED), "save-first")
    changes = jobspec.compare(jobspec.parse(RUNNING, "a"), jobspec.parse(first["step_one"], "b"))
    assert [(c.field, c.after, c.effect) for c in changes] == [("kill_timeout", "9m", "in-place")]


def test_waiting_finds_the_first_time_inside_the_policy():
    got = check(merged=CLEARED)
    wait = way(got, "wait")
    assert wait["ok"] and wait["lost"] <= 3600 and not any(r["late"] for r in wait["runs"])
    before = at(wait["starts_at"]) - timedelta(minutes=5)
    earlier = check(merged=CLEARED, ship_at=before.isoformat())
    assert not way(earlier, "chosen")["ok"]


def test_a_solver_that_ignores_the_signal_turns_the_advice_to_waiting():
    deaf = CLUSTER.replace("saves_on: SIGTERM", "saves_on: none")
    got = check(merged=CLEARED, cluster=deaf)
    assert run(got, "now", 0)["cause"] == "never-saves"
    assert not way(got, "save-first")["ok"] and got["recommended"] == "wait"


def test_the_wrong_signal_means_no_checkpoint_and_step_one_sets_the_right_one():
    usr1 = CLUSTER.replace("saves_on: SIGTERM", "saves_on: SIGUSR1")
    long_running = RUNNING.replace('"30s"', '"10m"')
    raised = usr1.replace("cleared: true,", "cleared: true, max_kill_timeout: 10m,")
    got = check(running=long_running, merged=CLEARED, cluster=raised)
    assert run(got, "now", 0)["cause"] == "wrong-signal" and run(got, "now", 0)["signal"] == "SIGTERM"
    assert 'kill_signal = "SIGUSR1"' in way(got, "save-first")["step_one"]
    assert way(got, "save-first")["lost"] == 0


def test_no_room_leaves_the_old_run_alive_and_the_merge_never_lands():
    # 300 GB fits no node, so Nomad keeps the old run and the rollout stands still.
    got = check(merged=CLEARED.replace("memory = 96000", "memory = 300000"))
    now = way(got, "now")
    assert run(got, "now", 0)["fate"] == "no-room" and run(got, "now", 1)["fate"] == "behind"
    assert now["lost"] == 0 and not now["ok"] and got["verdict"]["level"] == "stop"


def test_side_by_side_needs_free_gpus():
    got = check(merged=CLEARED)
    assert not way(got, "beside")["possible"] and "0 of 5" in way(got, "beside")["why"]
    spare = CLUSTER.replace("# Other work", "  - {name: shop-gpu-04, datacenter: shop, cleared: true, cpu: 64000, "
                            'memory: 256000, gpus: 4, meta: {cleared: "yes"}}\n# Other work')
    beside = way(check(merged=CLEARED, cluster=spare), "beside")
    assert beside["possible"] and beside["ok"] and beside["lost"] == 0 and "2 of 5" in beside["why"]
    assert at(beside["done_at"]) == datetime(2026, 3, 13, 2, 30)


def test_a_change_that_is_only_in_place_may_ship():
    got = check(merged=RUNNING.replace("priority    = 70", "priority    = 80"))
    assert got["verdict"]["level"] == "go" and got["recommended"] == "now"
    assert {r["fate"] for r in way(got, "now")["runs"]} == {"kept"}
    assert check(merged=RUNNING)["verdict"]["level"] == "go"


def test_a_looser_policy_lets_it_ship_unless_the_floor_would_wait():
    loose = CLUSTER.replace("max_lost_work: 1h", "max_lost_work: 40h")
    assert not way(check(merged=CLEARED, cluster=loose), "now")["ok"]
    late_ok = loose.replace("2026-03-12 20:00", "2026-03-14 20:00").replace("2026-03-13 04:00", "2026-03-14 04:00")
    assert check(merged=CLEARED, cluster=late_ok)["recommended"] == "now"


def test_batch_runs_are_all_stopped_at_once():
    batch = [t.replace('"service"', '"batch"').replace(
        '  update {\n    max_parallel      = 1\n    min_healthy_time  = "10s"\n    healthy_deadline  = "10m"\n'
        '    progress_deadline = "30m"\n  }\n', "") for t in (RUNNING, CLEARED)]
    got = check(*batch)
    assert {r["stops_at"] for r in way(got, "now")["runs"]} == {"2026-03-12T16:10:00"}


def test_canary_keeps_old_runs_until_someone_promotes():
    spare = CLUSTER.replace("gpus: 2, meta", "gpus: 4, meta")
    canary = CLEARED.replace("max_parallel      = 1", "max_parallel      = 1\n    canary            = 1")
    got = check(merged=canary, cluster=spare)
    assert {r["fate"] for r in way(got, "now")["runs"]} == {"until-promoted"} and way(got, "now")["lost"] == 0


def test_dispatched_children_and_fewer_workers():
    parent = [t.replace('  priority    = 70\n', "  priority    = 70\n  parameterized {}\n") for t in (RUNNING, CLEARED)]
    assert {r["fate"] for r in way(check(*parent), "now")["runs"]} == {"kept"}
    fewer = check(merged=RUNNING.replace("count = 5", "count = 3"))
    assert [r["fate"] for r in way(fewer, "now")["runs"]] == ["kept", "kept", "kept", "stopped", "stopped"]


@pytest.mark.parametrize(("part", "bad", "words"), [
    ("merged", "job {", "not valid HCL"),
    ("merged", MERGED.replace('"10m"', '"ten"'), "kill_timeout"),
    ("merged", MERGED.replace("count = 5", "count = var.n"), "count"),
    ("cluster", "nodes: [", "not valid YAML"),
    ("cluster", "[]", "now"),
    ("cluster", CLUSTER.replace("node: shop-gpu-03", "node: shop-gpu-99"), "shop-gpu-99"),
    ("cluster", CLUSTER.replace("index: 4", "index: 3"), "index 3"),
    ("cluster", CLUSTER.replace("ends: 2026-03-12 17:50", "ends: 2026-03-10 17:50"), "ends before"),
    ("cluster", CLUSTER.replace("checkpoint_every: 4h", "checkpoint_every: 0s"), "checkpoint_every"),
])
def test_bad_input_names_the_problem(part, bad, words):
    with pytest.raises(jobspec.InputError, match=words):
        check(**{part: bad})


def test_a_slow_start_makes_nomad_give_up_after_the_first_step():
    # 6m start up + 10s healthy is more than Nomad's default healthy_deadline of 5m.
    default = CLEARED.replace('    healthy_deadline  = "10m"\n', "")
    got = check(merged=default)
    assert [r["fate"] for r in way(got, "now")["runs"]] == ["replaced"] + ["gave-up"] * 4
    assert way(got, "now")["lost"] == hms(1, 30)
    # Saving first loses nothing, but the merge still never lands.
    assert not any(w["ok"] for w in got["ways"]) and got["verdict"]["level"] == "stop"
    assert any("healthy_deadline" in reason for reason in got["verdict"]["reasons"])
    assert way(got, "save-first")["done_at"] is None
    assert not way(check(merged=default.replace("max_parallel      = 1", "max_parallel      = 5")), "save-first")["ok"]
    assert check(merged=RUNNING.replace('    healthy_deadline  = "10m"\n', ""))["verdict"]["level"] == "go"


def test_fully_live_is_when_the_last_new_worker_is_healthy():
    # Last kill 16:36:40 + 30s grace + 6m start up + 10s healthy.
    assert at(way(check(), "now")["done_at"]) == datetime(2026, 3, 12, 16, 43, 20)
    # Kills at 16:30, + 9:50, + 9:20, + 8:30, + 8:00 = 17:05:40, then 4m30s save + 6m10s.
    assert at(way(check(merged=CLEARED), "save-first")["done_at"]) == datetime(2026, 3, 12, 17, 16, 20)
    stuck = check(merged=CLEARED.replace("memory = 96000", "memory = 300000"))
    assert way(stuck, "now")["done_at"] is None


def test_a_run_killed_right_on_its_checkpoint_is_not_called_saved():
    # Run 4 is alone on its node and is killed at 16:36:40, exactly 2 x 4h after this start.
    exact = CLUSTER.replace("started: 2026-03-12 09:00", 'started: "2026-03-12 08:36:40"')
    got = check(merged=CLEARED, cluster=exact)
    assert run(got, "now", 4)["lost"] == 0 and not run(got, "now", 4)["saved"]
    # Twenty minutes later it would lose work, so its node belongs in the preparation.
    assert "shop-gpu-03" in way(got, "save-first")["restart"]
    alone = CLUSTER.split("  - index: 1")[0].replace("started: 2026-03-12 06:40", "started: 2026-03-12 08:10")
    only = check(merged=CLEARED, cluster=alone)
    assert only["recommended"] == "now" and "will save" not in " ".join(only["verdict"]["reasons"])


def test_waiting_says_when_it_counts_on_an_idle_worker():
    got = check(merged=CLEARED)
    assert way(got, "wait")["idle"] and not way(got, "save-first")["idle"]


def test_a_waiting_canary_says_what_promoting_does():
    spare = CLUSTER.replace("gpus: 2, meta", "gpus: 4, meta")
    canary = CLEARED.replace("max_parallel      = 1", "max_parallel      = 1\n    canary            = 1")
    got = check(merged=canary, cluster=spare)
    assert "Promoting" in " ".join(got["verdict"]["reasons"]) and way(got, "now")["done_at"] is None


@pytest.mark.parametrize("bad", [
    MERGED.replace("    count = 5\n", "    count = 5\n    constraint = 4\n"),
    MERGED.replace("  priority    = 70\n", '  constraint = "x"\n'),
    MERGED.replace("      env {", "      constraint = 4\n      env {"),
    MERGED.replace('device "nvidia/gpu" {\n          count = 2\n        }', 'device = "x"'),
    MERGED.replace('device "nvidia/gpu" {', "device {"),
    MERGED.replace('driver       = "docker"', 'driver       = ["docker"]'),
    MERGED.replace('["shop", "cloud"]', "[[1], {}]"),
])
def test_a_malformed_block_is_an_answer_and_not_a_crash(bad):
    assert bad != MERGED
    try:
        check(merged=bad)
    except jobspec.InputError as error:
        assert str(error)
