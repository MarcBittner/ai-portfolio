from tsdb_expert import agent, evaluate


def test_eval_passes_offline():
    rep = evaluate.run()
    assert rep["passed"] and rep["n"] == 48


def test_eval_can_fail(monkeypatch):
    real = agent.investigate

    def broken(sid, seed=0):
        inv = real(sid, seed)
        inv["conclusion"]["cause"] = "slow_query"
        return inv

    monkeypatch.setattr(evaluate, "investigate", broken)
    assert not evaluate.run(seeds=(0,))["passed"]
