from mfad import evaluate


def test_eval_passes_and_scores_are_perfect():
    r = evaluate.run()
    assert r["passed"] is True
    assert r["whitebox"]["precision"] == 1.0 and r["whitebox"]["recall"] == 1.0
    assert r["whitebox"]["decoys_cleared"] == r["whitebox"]["decoys_total"] == 6
    assert r["assessment"]["precision"] == 1.0 and r["assessment"]["recall"] == 1.0
    assert r["assessment"]["confirmed"] == r["assessment"]["probes"] == 8
    assert r["assessment"]["decoys_cleared"] == r["assessment"]["decoys_total"] == 4
    assert r["assessment"]["corroborated"] == 6 and r["assessment"]["merged"] == 13
    assert r["cicd"]["overall"]["precision"] == 1.0 and r["cicd"]["overall"]["recall"] == 1.0
    assert r["cicd"]["gate"] == "BLOCK"
    assert r["cicd"]["workflow"]["correct"] == 2 and r["design"]["correct"] == 3
    assert r["triage"]["findings"] == 15
    assert "regression guard" in r["note"]
