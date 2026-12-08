from gpuq import evals, intake, llm, nodes, sim


def test_sim_is_deterministic_and_bounded():
    a, b = sim.simulate(sim.Options()), sim.simulate(sim.Options())
    assert a == b
    assert 0 < a["utilisation"] <= 100


def test_never_more_gpus_than_a_node_has():
    free = {0: 8, 1: 3}
    assert sim.place(free, 16, True) is None
    assert sim.place(free, 2, True) == {1: 2}
    assert sim.place(free, 2, False) == {0: 2}


def test_backfill_starts_a_short_job_without_delaying_the_head():
    jobs = [sim.Job("a", "research", 8, 10, 0), sim.Job("big", "research", 16, 5, 1), sim.Job("small", "research", 8, 3, 2)]
    plain = sim.simulate(sim.Options(nodes=2), jobs, ())["jobs"]
    filled = sim.simulate(sim.Options(nodes=2, backfill=True), jobs, ())["jobs"]
    assert plain["small"]["wait"] > filled["small"]["wait"] == 0
    assert filled["big"]["wait"] == plain["big"]["wait"] == 9


def test_failure_loses_only_work_since_checkpoint():
    jobs = [sim.Job("a", "research", 8, 10, 0)]
    out = sim.simulate(sim.Options(nodes=1, checkpoint_hours=4, repair_hours=2), jobs, ((5.0, 0),))
    assert out["lost_gpu_hours"] == 8
    assert out["jobs"]["a"]["state"] == "done"
    assert out["useful_gpu_hours"] == 80


def test_roadmap_is_ranked():
    rows = sim.roadmap()["projects"]
    assert [r["per_eng_week"] for r in rows] == sorted((r["per_eng_week"] for r in rows), reverse=True)


def test_model_cannot_invent_numbers():
    text = "research needs some GPUs for 4 hours"
    assert intake.parse_model('{"gpus": 8, "hours": 4, "team": "research"}', text) is None
    assert intake.parse_model('{"gpus": null, "hours": 4, "team": "research"}', text)["gpus"] is None
    assert intake.parse_model("sure!", text) is None


def test_policy_limits():
    assert intake.check(intake.rules_extract("research needs 12 GPUs for 4 hours"))[0] == "refused"
    spec = intake.rules_extract("platform needs 16 GPUs for 2 hours")
    assert intake.check(spec)[0] == "accepted"
    files = intake.artifacts(spec)
    assert "--nodes=2" in files["slurm"] and "nvidia.com/gpu: 8" in files["kubernetes"]


def test_lifecycle_refuses_shortcuts_and_poisoned_logs():
    f = nodes.Fleet()
    f.move("gpu-01", "draining", "t")
    f.move("gpu-01", "repair", "t")
    try:
        f.move("gpu-01", "in_service", "t")
    except nodes.Refused:
        pass
    else:
        raise AssertionError("repair must go through validating")
    assert nodes.injected(nodes.SAMPLES["gpu-02"])
    assert f.propose("gpu-02", "healthy", True, True)["approvable"] is False


def test_unrecognised_log_is_not_called_healthy():
    assert nodes.rules_triage("GPU 6 missing from lspci after reboot") == "unknown"


def test_eval_gate_passes_and_can_fail():
    result = evals.run()
    assert result["passed"] and result["misses"]


def test_grounding():
    assert llm.grounded("Recovers $1,262 a week.", "recovers $1262 a week")
    assert not llm.grounded("Recovers $9999.", "recovers $1262")
