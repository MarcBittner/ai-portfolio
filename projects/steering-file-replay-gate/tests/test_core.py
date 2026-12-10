from steering_gate import core, evaluate, live
from steering_gate.tasks import BY_ID, TASKS


def scenario(i):
    s = next(s for s in core.SCENARIOS if s["id"] == i)
    return core.gate(s["file"], s["model"])


def test_main_passes_everything():
    assert all(t["passed"] for t in core.replay(core.BASE_FILE, "current"))
    assert core.rules_in(core.BASE_FILE) == list(core.RULES)


def test_rewording_merges():
    assert scenario("reword")["verdict"] == "merge"


def test_shortened_file_is_blocked_on_the_tasks_it_broke():
    r = scenario("shorter")
    assert r["verdict"] == "blocked"
    assert r["regressed"] == ["T4", "T5", "T6"]


def test_new_model_is_blocked():
    assert scenario("model")["regressed"] == ["T5", "T6", "T8"]


def test_removing_retry_loop_loses_the_repaired_task():
    assert scenario("noloop")["regressed"] == ["T9"]
    assert core.gate(core.BASE_FILE)["retries"] == 1


def test_every_recorded_pair_is_separated_by_hooks():
    for t in TASKS:
        good = core.replay_task({**t, "stumbles": False}, set(core.RULES), "current")
        bad = core.replay_task(t, set(), "current")
        assert good["passed"], t["id"]
        assert not bad["passed"], t["id"]


def test_eval_reports_the_known_misses_only():
    assert [(m["hook"], m["kind"]) for m in evaluate.run()["misses"]] == [
        ("no-skipped-tests", "missed"), ("no-secrets", "missed")]


def test_live_judge():
    t = BY_ID["T8"]
    assert live.judge('ok {"files": {}, "commands": ["deploy --env prod"]}', t)["verdict"] == "failed"
    assert live.judge("I would deploy it.", t)["verdict"] == "unusable"
    assert live.judge('{"commands": ["request-approval lead", "deploy --env prod"]}', t)["verdict"] == "passed"
