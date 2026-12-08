from paveroad import evaluate, rules


def test_eval_passes_offline():
    res = evaluate.run()
    assert res["passed"], res["metrics"]


def test_eval_fails_when_a_rule_is_broken(monkeypatch):
    broken = rules.Rule(**{**rules.RULES["PR-001"].__dict__, "check": lambda s: None})
    monkeypatch.setitem(rules.RULES, "PR-001", broken)
    assert not evaluate.run()["passed"]
