"""From counters that only grow to use per hour."""

import json
from pathlib import Path

import pytest

from splitpicker import usage

DATA = Path(usage.__file__).parent / "data"


def snap(ms, blocks=0, wal=0, reset="r0"):
    return (ms, blocks, wal, reset)


def test_counter_set_back_to_zero_never_gives_a_negative_hour():
    snapshots = {0: {"a": snap(1000, 10)}, 1: {"a": snap(1600, 16)}, 2: {"a": snap(50, 2, reset="r1")}}
    hours, marked = usage.deltas(snapshots, 2)
    assert hours["a"]["ms"] == [600, 50]
    assert hours["a"]["reads"] == [6, 2]
    assert marked == set()


def test_missing_snapshot_spreads_the_use_over_both_hours_and_marks_them():
    snapshots = {0: {"a": snap(0)}, 1: {"a": snap(100)}, 3: {"a": snap(700)}, 4: {"a": snap(800)}}
    hours, marked = usage.deltas(snapshots, 4)
    assert hours["a"]["ms"] == [100, 300, 300, 100]
    assert marked == {1, 2}


def test_shares_come_from_statements_and_the_total_from_the_server():
    cpu = usage.processors({"a": {"ms": [300]}, "b": {"ms": [100]}}, [2.0])
    assert cpu == {"a": [1.5], "b": [0.5]}


def test_every_hour_the_users_add_up_to_the_server_total():
    platform = usage.load(DATA / "main")
    assert len(platform.server) == 744
    for h, total in enumerate(platform.server):
        assert sum(u["cpu"][h] for u in platform.use.values()) == pytest.approx(total, abs=1e-9)
    assert len(platform.use) == 9


def test_the_reader_recovers_the_written_answers():
    platform = usage.load(DATA / "main")
    answers = json.loads((DATA / "answers.json").read_text())
    assert sorted(platform.marked) == answers["missing_hours"]
    for user, right in answers["users"].items():
        got = platform.use[user]
        assert sum(got["cpu"]) == pytest.approx(right["cpu_total"], rel=1e-4)
        assert sum(got["reads"]) == pytest.approx(right["reads_total"], rel=1e-9)
        assert sum(got["writes"]) == pytest.approx(right["wal_total"] / 4096, rel=1e-9)
        picked = [0, answers["missing_hours"][0], answers["missing_hours"][1], answers["reset_after_hour"], 743]
        assert [got["reads"][h] for h in picked] == pytest.approx(right["reads_samples"], abs=0.5)
        # In the two spread hours the processors follow the server's own figure, so only the others are compared.
        plain = [got["cpu"][picked[i]] for i in (0, 3, 4)]
        assert plain == pytest.approx([right["cpu_samples"][i] for i in (0, 3, 4)], abs=6e-4)


def test_the_nightly_job_is_about_six_percent():
    platform = usage.load(DATA / "main")
    everything = sum(sum(u["cpu"]) for u in platform.use.values())
    assert sum(platform.use["nightly_job"]["cpu"]) / everything == pytest.approx(0.06, abs=0.004)


def test_the_generator_still_writes_the_committed_files(tmp_path):
    from splitpicker import generate

    generate.write_platform(tmp_path, generate.MAIN, 11)
    for name in ("clients.json", "server.csv", "snapshots.csv"):
        assert (tmp_path / name).read_bytes() == (DATA / "main" / name).read_bytes()
