from kyb_desk import evalset, extract
from kyb_desk.chart import map_label
from kyb_desk.synth import APPLICANTS, applicant_text, render, statements


def spec(i):
    return APPLICANTS[i]["spec"]


def test_exact_alias_is_automatic():
    m = map_label("Net sales", "rev")
    assert (m.account, m.method, m.status) == ("revenue", "alias", "auto")


def test_hazard_word_sends_a_near_match_to_review():
    m = map_label("Notes receivable, net of current portion", "nca")
    assert m.status == "review"
    m = map_label("Total long-term liabilities", "ltl")
    assert m.status == "review"


def test_harmless_extra_words_are_accepted():
    m = map_label("Accounts payable, net", "cl")
    assert (m.account, m.status) == ("payables", "auto")


def test_unknown_liability_is_bucketed_but_reviewed_when_debt_like():
    assert map_label("Customer deposits", "cl", 0.001).status == "auto"
    assert map_label("Capital lease obligations", "ltl", 0.0).status == "review"
    assert map_label("Credit card clearing", "cl", 0.05).status == "review"


def test_clean_statements_tie_for_every_applicant_without_a_fault():
    for a in APPLICANTS:
        text, _ = render(a["spec"])
        doc = extract.parse(text)
        assert doc.problems == []
        assert extract.tie_out(doc, extract.map_lines(doc)) == []


def test_parse_reads_thousands_and_sorts_columns():
    ng = extract.parse(render(spec(1))[0])
    assert ng.multiplier == 1000 and ng.years == [2023, 2024, 2025]
    rev = next(ln for ln in ng.lines if ln.label == "Revenue")
    assert rev.values[-1] == statements(spec(1))[2025]["revenue"]
    bw = extract.parse(render(spec(2))[0])
    rev = next(ln for ln in bw.lines if ln.label == "Gross receipts or sales")
    assert rev.values[-1] == statements(spec(2))[2025]["revenue"]


def test_parenthesis_is_negative_and_dash_is_zero():
    assert extract.parse_amount("(140,000)") == -140000
    assert extract.parse_amount("—") == 0
    assert extract.parse_amount("$1,204,331") == 1204331


def test_digit_swap_is_found_and_the_fix_is_the_original_value():
    text, _ = applicant_text(APPLICANTS[5])
    doc = extract.parse(text)
    finds = extract.tie_out(doc, extract.map_lines(doc))
    assert len(finds) == 1 and finds[0]["rule"] == "tie:total_current_assets"
    s = finds[0]["suggestions"][0]
    assert s["kind"] == "digit-swap" and s["to"] == statements(spec(5))[2025]["inventory"]
    fixed = extract.tie_out(doc, extract.map_lines(doc), {(s["line"], s["year"]): s["to"]})
    assert fixed == []


def test_ratios_for_the_leveraged_applicant():
    doc = extract.parse(render(spec(2))[0])
    r = extract.ratios(doc, extract.map_lines(doc))[2025]
    assert 1.1 < r["dscr"] < 1.2 and r["leverage"] > 3.0


def test_eval_gate_passes_and_lists_its_known_gap():
    r = evalset.run_all()
    assert r["gate"]["pass"]
    assert r["tieout"]["detection_rate"] == 1.0 and r["tieout"]["false_alarms_on_clean"] == 0
    assert any(x["known_gap"] for x in r["mapping"]["rows"])
    assert r["mapping"]["unsafe_rate"] <= 0.03


def test_eval_catches_a_regression_in_the_hazard_rule(monkeypatch):
    from kyb_desk import chart

    base = evalset.run_mapping()["unsafe"]
    monkeypatch.setattr(chart, "keyword_hint", lambda *a: None)
    assert evalset.run_mapping()["unsafe"] > base
    assert not evalset.run_all()["gate"]["pass"] or evalset.run_mapping()["unsafe_rate"] > 0.0
