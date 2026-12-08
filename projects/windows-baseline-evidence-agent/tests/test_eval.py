from wbe.evaluation import evaluate


def test_gate_passes_and_every_label_is_correct():
    e = evaluate()
    assert e["gate"]["pass"], e["gate"]
    assert all(r["correct"] for r in e["rows"])
    assert e["by_split"]["holdout"]["unsafe"] > 0 and e["by_split"]["dev"]["unsafe"] > 0
