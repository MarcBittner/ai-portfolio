from credential_review import evaluate


def test_eval_passes_and_reproduces():
    a, b = evaluate.run(), evaluate.run()
    assert a["passed"] and a == b
    assert a["converged"] == 1.0 and a["clean_controls"] > 10
    assert all(v["precision"] >= 0.95 and v["recall"] >= 0.95 for v in a["per_rule"].values())
