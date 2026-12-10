import pytest

from canary import data, judge, runbook


def v(kind, seed=1):
    return judge.judge(data.generate(kind, seed))


def test_generator_is_deterministic():
    assert data.generate("clean", 3) == data.generate("clean", 3)
    assert data.generate("clean", 3) != data.generate("clean", 4)


@pytest.mark.parametrize("kind,want", [("clean", "promote"), ("cpu-bloat", "hold"), ("mtls-off", "rollback"),
                                       ("peak-surge", "hold"), ("thin-window", "hold"), ("bad-migration", "rollback")])
def test_verdict_per_cause(kind, want):
    assert v(kind)["verdict"] == want


def test_mtls_is_a_hard_gate():
    r = v("mtls-off")
    assert r["hard_gate"] and "no override" in r["reasons"][0]


def test_sick_baseline_does_not_blame_canary():
    r = v("peak-surge")
    assert r["burn"]["baseline"] >= judge.SICK_BASELINE_BURN and "not the cause" in r["reasons"][0]


def test_thin_window_says_extend_not_rollback():
    r = v("thin-window")
    assert r["canary"]["n"] < judge.MIN_SAMPLES and "Extend the window" in r["reasons"][0]


def test_zscore_edges():
    assert judge.zscore(0, 0, 1, 10) == 0.0
    assert judge.zscore(0, 100, 0, 100) == 0.0
    assert judge.zscore(10, 100, 1, 100) > 2.5


def test_first_detection_is_early():
    scn = data.generate("bad-migration", 1)
    assert judge.first_detection(scn) == judge.MIN_DETECT_MINUTES
    assert judge.first_detection(data.generate("clean", 1)) is None


def test_runbook_is_forward_fix_for_one_way_migration():
    scn = data.generate("bad-migration")
    steps = runbook.runbook(scn, judge.judge(scn))
    assert any("one-way" in s and "forward fix" in s for s in steps)
    clean = data.generate("clean")
    assert "25% to 50%" in runbook.runbook(clean, judge.judge(clean))[0]
    assert "weight: 50" in runbook.virtualservice(clean, judge.judge(clean))
    assert "weight: 0" in runbook.virtualservice(scn, judge.judge(scn))


def test_mtls_runbook_restores_strict_and_rolls_back_chart():
    scn = data.generate("mtls-off")
    steps = runbook.runbook(scn, judge.judge(scn))
    assert any("STRICT" in s for s in steps) and any("helm rollback" in s for s in steps)


def test_validate_accepts_generated_and_rejects_garbage():
    assert judge.validate(data.generate("clean"))["canary"]
    for bad in ([], {"baseline": [], "canary": []}, {**data.generate("clean"), "slo": 50}):
        with pytest.raises(judge.ScenarioError):
            judge.validate(bad)
    scn = data.generate("clean")
    scn["canary"][0]["err"] = scn["canary"][0]["n"] + 1
    with pytest.raises(judge.ScenarioError):
        judge.validate(scn)
    scn = data.generate("clean")
    scn["canary"][0]["n"] = "x"
    with pytest.raises(judge.ScenarioError):
        judge.validate(scn)


def test_next_weight():
    assert [judge.next_weight(w) for w in (1, 5, 25, 50, 100)] == [5, 25, 50, 100, 100]
