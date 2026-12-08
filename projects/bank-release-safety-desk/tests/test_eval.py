from releasegate import evaluate


def test_eval_passes_its_floors():
    res = evaluate.run()
    assert res["passed"], res["metrics"]
    assert res["metrics"]["gate_catches_defect"] == 1.0 and res["n_cases"] == 8
