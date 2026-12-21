from fastapi.testclient import TestClient

from ptrun import sim
from ptrun.api import app

client = TestClient(app)


def post(path, **body):
    return client.post(path, json={"session": "t", **body})


def test_overlap_cuts_turnaround_without_changing_the_curve_shape():
    a = sim.run(sim.Config(mode="rl"))
    b = sim.run(sim.Config(mode="rl", overlap=True))
    assert b["wall_seconds"] < 0.8 * a["wall_seconds"]
    assert b["goodput_utilization"] > a["goodput_utilization"]
    assert "straggler" in a["bottleneck"]


def test_crash_without_checkpoints_recomputes_everything_and_checkpoints_fix_it():
    clean = sim.run(sim.Config(mode="sft"))
    bare = sim.run(sim.Config(mode="sft", fault="worker_crash", fault_step=42))
    saved = sim.run(sim.Config(mode="sft", fault="worker_crash", fault_step=42, checkpoint_every=10))
    assert bare["recomputed_steps"] == 42 and saved["recomputed_steps"] == 2
    assert saved["wall_seconds"] < bare["wall_seconds"]
    assert bare["series_hash"] == saved["series_hash"] == clean["series_hash"]
    assert [e["kind"] for e in saved["events"] if e["kind"] in ("fault", "detect", "recover")] == ["fault", "detect", "recover"]


def test_nan_loss_rolls_back_to_last_checkpoint():
    r = sim.run(sim.Config(mode="opd", fault="nan_loss", fault_step=33, checkpoint_every=10))
    assert r["recomputed_steps"] == 3
    assert any("quarantined" in e["detail"] for e in r["events"])
    assert len(r["series"]) == 60


def test_sweep_picks_a_middle_interval_for_a_late_crash():
    rows = sim.checkpoint_sweep(sim.Config(mode="rl"))
    assert rows[0]["wall_seconds"] > 1.3 * min(r["wall_seconds"] for r in rows)
    best = min(rows, key=lambda r: r["wall_seconds"])
    assert 0 < best["checkpoint_every"] < 40


def test_registry_lineage_and_replay():
    r = post("/api/run", mode="sft", checkpoint_every=20).json()
    models = client.get("/api/registry", params={"session": "t"}).json()["models"]
    mine = [m for m in models if m["run"] == r["run_id"]]
    assert [m["step"] for m in mine] == [20, 40, 60] and mine[1]["parent"] == mine[0]["version"]
    assert post("/api/replay", run_id=r["run_id"]).json()["identical"]


def test_compare_and_validation():
    a = post("/api/run", mode="rl").json()
    b = post("/api/run", mode="rl", overlap=True).json()
    c = client.get("/api/compare", params={"session": "t", "a": a["run_id"], "b": b["run_id"]}).json()
    assert c["config_diff"] == {"overlap": {"a": False, "b": True}} and c["turnaround_change"] > 0.2
    assert post("/api/run", steps=5).status_code == 422
    assert post("/api/run", mode="bogus").status_code == 422
    assert client.get("/health").status_code == 200
