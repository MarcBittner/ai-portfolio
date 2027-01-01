import inspect

from benchreplay import count, generator, replay


def test_the_checker_does_not_read_the_labels(tmp_path):
    generator.main(str(tmp_path))
    with_labels = [replay.check(p.read_bytes()).answer for p in sorted(tmp_path.glob("*.bin"))]
    (tmp_path / "truth.json").unlink()
    without = [replay.check(p.read_bytes()).answer for p in sorted(tmp_path.glob("*.bin"))]
    assert len(without) == 240 and with_labels == without
    source = inspect.getsource(replay)
    assert "generator" not in source and "truth" not in source and "from . import bench" not in source


def test_no_software_fault_is_blamed_on_the_bench():
    t = count.trial()
    assert t["runs"] == 240
    assert t["software_blamed_on_bench"] == 0
    assert sum(sum(row.values()) for row in t["table"].values()) == 240
    assert t["right"] + t["no_answer"] + len(t["wrong"]) == 240


def test_rerunning_waves_real_software_faults_through():
    r = count.trial()["rerun"]
    assert 0 < r["software_waved_through"] <= r["software_faults"]


def test_the_weekend_parts_add_up_to_the_whole():
    w = count.weekend()
    assert w["runs"] == 24
    assert sum(p["runs"] for p in w["parts"]) == w["runs"]
    assert sum(p["hours"] for p in w["parts"]) == w["hours"]
    assert sum(p["runs"] for p in w["parts"] if p["kind"] == "bench") == w["bench_runs"]
    assert w["top"]["hours"] == max(p["hours"] for p in w["parts"] if p["kind"] == "bench")
