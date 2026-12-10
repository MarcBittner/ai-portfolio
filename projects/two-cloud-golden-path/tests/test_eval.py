from twocloud import evaluate, gate


def test_eval_passes_offline():
    res = evaluate.run()
    assert res["passed"], res


def test_eval_fails_when_the_gate_is_blind(monkeypatch):
    monkeypatch.setattr(gate, "ADDED", [(r, t, r"(?!x)x") for r, t, _ in gate.ADDED])
    assert not evaluate.run()["passed"]
