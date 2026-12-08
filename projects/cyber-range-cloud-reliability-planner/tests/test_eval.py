from rangerel import evaluate


def test_eval_gate_passes():
    r = evaluate.run()
    assert r["passed"], r["misses"]
    assert r["cases"] == 6 + 6 * 12 + 6 and not r["misses"]


def test_eval_is_reproducible():
    assert evaluate.run(5) == evaluate.run(5)
