import pytest

from dataroom import corpus, llm, sqltool
from dataroom.artifacts import compose
from dataroom.claims import check, parse_deck
from dataroom.ingest import Cfg, parse_money, parse_month


def test_money_formats():
    assert parse_money("$12,400") == 12400
    assert parse_money("(1,200)") == -1200
    assert parse_money("(1,200)", Cfg(paren_negative=False)) == 1200
    assert parse_money("see note") is None


def test_month_formats():
    assert {parse_month(v) for v in ("2025-03", "Mar-25", "03/2025", "2025-03-31")} == {"2025-03"}
    assert parse_month("2025-13") is None


def test_ingest_roles_and_quarantine(room):
    roles = {n: r.role for n, r in room.reports.items()}
    assert roles["billing_export.csv"] == "billing"
    assert roles["pnl_2025.csv"] == "pnl_wide"
    assert roles["ar_aging.tsv"] == "ar_aging"
    reasons = [q.reason for q in room.reports["billing_export.csv"].quarantined]
    assert any("out of range" in r for r in reasons) and any("summary" in r for r in reasons)
    assert room.reports["billing_export.csv"].duplicates == 1


def test_customer_found_by_elimination(room):
    m = room.reports["billing_export.csv"].mapping["customer"]
    assert m["column"] == "Entity" and "elimination" in m["how"]


def test_names_join_across_files(room):
    assert {r["segment"] for r in room.billing} == {"Logistics", "Retail", "Healthcare", "Energy", "Financial", "Media"}


def test_metrics_against_hand_arithmetic(session):
    a = session.arts
    assert a["arr_2025"].value == pytest.approx(802_000 * 12)
    assert a["nrr_2025"].value == pytest.approx(725 / 660)
    assert a["grr_2025"].value == pytest.approx(580 / 660)
    assert a["logo_retention"].value == pytest.approx(10 / 12)


def test_claim_verdicts(files, room):
    v = {c["id"]: c["verdict"] for c in check(parse_deck(room.deck), room, files)}
    assert v["c3"] == "contradicted" and v["c9"] == "no_data" and v["c8"] == "needs_review"


def test_contradicted_nrr_names_the_definition(files, room):
    c3 = next(c for c in check(parse_deck(room.deck), room, files) if c["id"] == "c3")
    assert "churned customers are dropped" in c3["why"]


def test_comparator_reads_words_next_to_the_number():
    cl = {c["metric"]: c["cmp"] for c in parse_deck(corpus.DECK)}
    assert cl["arr_growth"] == "eq" and cl["ar_over_90_share"] == "lt" and cl["grr_2025"] == "gt"


@pytest.mark.parametrize("q", ["DROP TABLE billing", "SELECT 1; SELECT 2", "SELECT * FROM sqlite_master",
                               "SELECT load_extension('x')", "PRAGMA table_info(billing)"])
def test_sql_refused(room, q):
    with pytest.raises(sqltool.SqlRejected):
        sqltool.run(room, q)


def test_sql_runs_select(room):
    r = sqltool.run(room, "SELECT COUNT(*) FROM customers")
    assert r["rows"] == [[14]]


def test_compose(session):
    r = compose("arr_2025 * 0.5", session.arts)
    assert r["value"] == pytest.approx(4_812_000) and r["unit"] == "usd"
    with pytest.raises(ValueError):
        compose("__import__('os')", session.arts)


def test_number_guard():
    assert llm.unsupported("ARR 9.6 and 150", llm.allowed_numbers(["9.6"])) == {"150"}
    assert llm.unsupported("3 claims at 9.6", llm.allowed_numbers(["9.6"])) == set()


def test_eval_gate_catches_regressions():
    from dataroom.evalrun import run_eval
    assert run_eval("full")["gate"]["ok"]
    assert not run_eval("no_dedupe")["gate"]["ok"]
    assert not run_eval("survivors_nrr")["gate"]["ok"]
