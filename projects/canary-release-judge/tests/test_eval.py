from canary import evaluate


def test_eval_gate_passes_and_covers_every_cause():
    r = evaluate.run()
    assert r["passed"] and r["runs"] == 180
    assert {x["kind"] for x in r["rows"]} == set(evaluate.EXPECTED)
    assert r["metrics"]["rollback_recall"] == 1.0


def test_report_renders():
    assert "| pii-leak | rollback |" in evaluate.markdown(evaluate.run())
