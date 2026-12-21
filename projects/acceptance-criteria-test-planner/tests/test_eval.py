from actp import evaluate


def test_eval_gate_and_report_written(tmp_path, monkeypatch):
    r = evaluate.run()
    assert r["gate_pass"] is True
    assert r["field_checks"]["ok"] == r["field_checks"]["total"]
    assert r["tight_checks"]["ok"] == r["tight_checks"]["total"]
    assert r["question_checks"]["ok"] == r["question_checks"]["total"]
    assert r["field_checks"]["total"] > 50 and r["question_checks"]["total"] >= 10


def test_plan_does_not_import_evaluate():
    import ast
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src" / "actp" / "plan.py"
    tree = ast.parse(src.read_text())
    names = {n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert "evaluate" not in names
