from tqlp import evaluate


def test_eval_gate_passes_and_is_deterministic():
    a, b = evaluate.run(60), evaluate.run(60)
    assert a == b and a["passed"] and a["claims"] > 100
