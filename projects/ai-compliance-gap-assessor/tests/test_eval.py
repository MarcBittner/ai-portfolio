from gap.evaluation import evaluate


def test_gate_and_split_sizes():
    e = evaluate()
    assert e["gate"]["pass"]
    assert e["by_split"]["dev"]["n"] == 8 and e["by_split"]["holdout"]["n"] == 6
    assert e["overall"]["unrelated_clean"] == e["overall"]["unrelated_changes"] == 2
