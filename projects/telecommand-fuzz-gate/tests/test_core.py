import pytest

from tcfuzz import evaluate, fuzzer, gate, planner, replay
from tcfuzz import target as t


def test_valid_frames_execute_on_every_release():
    for release in t.RELEASES:
        for case in fuzzer.SEEDS:
            assert t.replay(release, [f.raw() for f in case])["fault"] is None


def test_eval_finds_every_planted_defect_with_no_false_alarm():
    r = evaluate.report()
    assert r["passed"]
    assert r["structured_found"] == len(t.DEFECTS)
    assert r["baseline_found"] < r["structured_found"]


VERDICTS = [("1.0", "BLOCK"), ("1.1", "BLOCK"), ("1.2", "BLOCK"), ("1.3", "PASS")]


@pytest.mark.parametrize("release,verdict", VERDICTS)
def test_gate_verdicts(release, verdict):
    assert gate.run(release)["verdict"] == verdict


def test_refactor_regression_is_caught_by_an_old_reproducer():
    reg = {r["defect"]: r for r in gate.run("1.2")["regressions"]}
    assert reg["mode-index"]["still_crashes"] and reg["mode-index"]["first_seen"] == "1.0"
    assert not reg["auth-bypass"]["still_crashes"]


def test_chains_replay_unsigned_from_the_radio():
    chains = gate.run("1.0")["chains"]
    assert chains
    for c in chains:
        frames = [bytes.fromhex(h) for h in c["frames"]]
        assert all(f[-6:-2] == b"\x00" * 4 for f in frames)
        assert t.replay("1.0", frames, halt_on_bypass=False)["fault"] == c["defect"]
        assert t.replay("1.3", frames, halt_on_bypass=False)["fault"] is None


def test_campaign_is_deterministic():
    a, b = fuzzer.campaign("1.0", 800), fuzzer.campaign("1.0", 800)
    assert [f["frames"] for f in a["findings"]] == [f["frames"] for f in b["findings"]]


def test_replay_cli_exit_codes(capsys):
    f = gate.run("1.0")["findings"][0]
    assert replay.main(["1.0", *f["frames"]]) == 1
    assert replay.main(["1.3", *f["frames"]]) == 0


BAD = [planner.BAD_PROPOSAL, "no json here", '{"focus": []}', '{"focus": "args"}', "{broken}"]


@pytest.mark.parametrize("bad", BAD)
def test_bad_plans_are_rejected(bad):
    with pytest.raises(planner.Rejected):
        planner.validate(bad)


def test_model_plan_falls_back_when_gateway_is_absent(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    p = planner.plan("1.1", use_model=True)
    assert p["source"]["tier"] == "offline rules" and p["rejected"]


@pytest.mark.parametrize("release", list(t.RELEASES))
def test_offline_plan_runs_on_every_release(release):
    assert planner.plan(release, use_model=False)["measured"]["verdict"]
