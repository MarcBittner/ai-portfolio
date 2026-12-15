import pytest

from rulebricks_demo import engine
from rulebricks_demo.engine import ExprError, Row, analyze, compile_expr
from rulebricks_demo.seed import Session


@pytest.mark.parametrize(
    "src",
    [
        "__import__('os').system('id')",
        "tier.upper() == 'gold'",
        "[x for x in tier]",
        "open('/etc/passwd')",
        "total ** 9999",
        "secret == 1",
        "lambda: 1",
    ],
)
def test_evaluator_rejects_unsafe_expressions(src):
    with pytest.raises(ExprError):
        compile_expr(src)


def test_evaluator_runs_a_row_condition():
    fn = compile_expr('tier == "gold" and total >= 500 and total < 1000')
    assert fn({"tier": "gold", "total": 750, "region": "west", "promo": "none"})
    assert not fn({"tier": "gold", "total": 1000, "region": "west", "promo": "none"})


def test_seed_table_is_a_clean_partition():
    s = Session()
    for v in s.versions:
        assert len(v.rows) == 12
        assert analyze(v.rows)["clean"], v.n


def test_seed_cases_pass_on_the_draft():
    s = Session()
    assert len(s.cases) == 8
    assert all(r["ok"] for r in s.run_cases(s.draft.rows))


def test_orders_are_deterministic_and_5000():
    assert len(engine.ORDERS) == 5000
    assert engine.ORDERS[0]["id"] == "RO-00001"
    assert {o["tier"] for o in engine.ORDERS} == set(engine.TIERS)


def test_evaluate_reports_matched_row():
    s = Session()
    out, trace = engine.evaluate(s.draft.rows, {"tier": "gold", "total": 750, "region": "east", "promo": "none"})
    assert (out.matched_n, out.discount_pct) == (6, 10)
    assert trace[-1]["hit"] and not any(t["hit"] for t in trace[:-1])


def test_analyze_finds_gap_and_overlap():
    rows = Session().draft.rows
    gap = [r.model_copy(update={"total_max": 1200}) if r.id == "r12" else r for r in rows]
    assert analyze(gap)["gaps"]["cells"] > 0
    ov = [r.model_copy(update={"total_min": 400}) if r.id == "r06" else r for r in rows]
    assert any({6, 7} <= set(o["rows"]) for o in analyze(ov)["overlaps"])


def test_row_validation():
    with pytest.raises(ValueError):
        Row(id="x", name="x", tier=[], region=["west"], promo=["none"], discount=1)
    with pytest.raises(ValueError):
        Row(id="x", name="x", tier=["gold"], region=["west"], promo=["none"], total_min=5, total_max=5, discount=1)
