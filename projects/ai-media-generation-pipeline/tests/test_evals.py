from mediagen import evals


async def test_eval_gate_passes_and_is_reproducible():
    a = await evals.run_all()
    b = await evals.run_all()
    assert a["passed"], a["checks"]
    assert a == b
    assert all(s["terminal_rate"] == 1.0 and s["double_charged"] == 0 for s in a["reliability"])
