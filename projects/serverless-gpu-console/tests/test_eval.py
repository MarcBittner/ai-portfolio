from gpu_console import evaluate


def test_eval_gate_passes_and_is_reproducible():
    a, b = evaluate.run(), evaluate.run()
    assert a["passed"], a["gate_results"]
    assert a["aggregate"] == b["aggregate"]


def test_eval_scores_held_out_half():
    rows = evaluate.trace_cases()
    assert len(rows) == 12
    assert all(r["default_slo_met"] is not None for r in rows)


def test_guard_cases_all_stay_in_quota():
    assert all(g["within_quota"] for g in evaluate.guard_cases())


def test_report_renders():
    assert "guard case" in evaluate.render(evaluate.run())
