from ztaccess import evaluate


def test_eval_reproduces_and_passes_gate():
    a, b = evaluate.run(), evaluate.run()
    assert a == b and a["gate_pass"]
    assert a["summary"]["scenarios"] == len(evaluate.SCENARIOS) >= 12


def test_eval_covers_every_cause():
    causes = {c["cause"] for c in evaluate.run()["classes"]}
    from ztaccess.engine import FIXES
    assert causes == set(FIXES)


def test_gate_fails_on_a_wrong_label(monkeypatch):
    bad = list(evaluate.SCENARIOS)
    n, b, m, c, v, r = bad[0]
    bad[0] = (n, b, m, c, "disqualify_early", r)
    monkeypatch.setattr(evaluate, "SCENARIOS", bad)
    assert not evaluate.run()["gate_pass"]
