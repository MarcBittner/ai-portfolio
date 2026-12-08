import json

from sqa.evaluation import BASELINE, evaluate


def test_eval_is_reproducible():
    assert evaluate() == evaluate()


def test_shipped_pipeline_meets_baseline_gate():
    rep = evaluate()
    assert rep["gate"]["pass"] is True
    o = rep["configs"][rep["shipped"]]["overall"]
    assert o["false_positive"] == 0.0 and o["citation_valid"] == 1.0
    assert o["auto_precision"] == 1.0


def test_gate_actually_compares_to_the_baseline(monkeypatch, tmp_path):
    from sqa import evaluation
    strict = tmp_path / "b.json"
    strict.write_text(json.dumps({"auto_recall": 1.0, "auto_precision": 1.0, "false_positive": 0.0,
                                  "citation_valid": 1.0}))
    monkeypatch.setattr(evaluation, "BASELINE", strict)
    assert evaluation.evaluate()["gate"]["pass"] is False
    assert BASELINE.exists()


def test_ungated_retrievers_answer_every_unanswerable_question():
    rep = evaluate()
    for name in ("bm25", "dense", "hybrid"):
        assert rep["configs"][name]["overall"]["false_positive"] == 1.0
    assert rep["configs"]["hybrid+gate"]["overall"]["false_positive"] == 0.0


def test_per_type_rows_and_both_splits_present():
    shipped = evaluate()["configs"]["hybrid+gate"]
    assert {"enc", "iam", "ir", "ret", "vend", "bcp", "sdlc", "hr", "priv", "none"} <= set(shipped["by_type"])
    assert set(shipped["by_split"]) == {"dev", "holdout"}
