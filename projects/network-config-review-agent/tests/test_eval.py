from netreview import checks, data, evaluate


def test_eval_passes_offline_and_is_reproducible():
    a, b = evaluate.run(), evaluate.run()
    assert a == b and a["passed"] and a["overall"]["f1"] == 1.0
    assert all(m["tp"] + m["fn"] > 0 for m in a["per_rule"].values())


def test_eval_fails_when_a_rule_is_broken(monkeypatch):
    monkeypatch.setattr(checks, "CT_ALERT", 2.0)
    res = evaluate.run()
    assert not res["passed"] and res["per_rule"]["NET-CT-001"]["fn"] == 2


def test_eval_fails_when_the_answer_key_is_wrong(monkeypatch):
    sc = data.SCENARIOS["clean-baseline"]
    monkeypatch.setitem(data.SCENARIOS, "clean-baseline", type(sc)(**{**sc.__dict__, "key": frozenset({("NET-DNS-001", "x")})}))
    assert not evaluate.run()["passed"]
