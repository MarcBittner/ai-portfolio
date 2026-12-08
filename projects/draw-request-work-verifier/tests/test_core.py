import pytest

from drawverify import evals, extract, verify
from drawverify.data import LOAN, SCENARIOS


@pytest.mark.parametrize("sentence,expected", [
    ("Framing: 85% complete, sheathing remaining.", 85),
    ("Framing finished on 3 of 4 buildings.", 75),
    ("Drywall not started.", 0),
    ("Foundations complete.", 100),
    ("The roof is about half done.", None),
    ("Framing is nearly complete.", None),
])
def test_rules(sentence, expected):
    hit = extract.rule_percent(sentence)
    assert (hit[0] if hit else None) == expected


def test_percent_capped():
    assert extract.rule_percent("Framing 140% complete")[0] == 100


def test_sentences_skip_date_line():
    s = extract.sentences("Inspection date: 2026-11-18\nSite work: 100% complete. Foundations complete.")
    assert s == ["Site work: 100% complete.", "Foundations complete."]


def test_model_answer_must_be_in_list(monkeypatch):
    class R:
        text, tier, model = "42", "fallback", "x"
    monkeypatch.setattr(extract.llm, "chat", lambda *a, **k: R())
    line = LOAN["lines"][3]
    assert extract.model_bucket("The roof is about half done.", line, "")[0] is None
    R.text = "50"
    assert extract.model_bucket("The roof is about half done.", line, "")[0] == 50


def test_model_unavailable_leaves_line_unresolved():
    ex = extract.extract(SCENARIOS["prose"]["report"], LOAN["lines"], use_model=False)
    assert ex["FRM"]["verified"] == 75
    assert ex["ROOF"]["verified"] is None and ex["ROOF"]["evidence"][0]["by"] == "unresolved"


def test_clean_approves_with_exact_cents():
    r = evals.run_scenario("clean")
    assert r["decision"] == "APPROVE" and r["findings"] == []
    f = r["figures"]
    assert f["approved"] == 22_600_000 and f["retainage"] == 2_260_000 and f["net_release"] == 20_340_000


def test_overclaim_reduces_and_blocks():
    r = evals.run_scenario("overclaim")
    checks = {(f["check"], f["where"]) for f in r["findings"]}
    assert {("OVERCLAIM", "FRM"), ("NO_EVIDENCE", "ROOF"), ("REGRESSION", "MEP"),
            ("STALE_INSPECTION", "report"), ("LIEN_WAIVER", "request")} <= checks
    assert r["decision"] == "HOLD"
    frm = next(x for x in r["lines"] if x["id"] == "FRM")
    assert frm["approved_pct"] == 70 and frm["approved"] == 42_000_000 * 10 // 100
    roof = next(x for x in r["lines"] if x["id"] == "ROOF")
    assert roof["approved"] == 0


def test_within_tolerance_is_not_overclaim():
    ex = {"FRM": {"evidence": [], "verified": 62}}
    r = verify.verify(LOAN, {"FRM": 65}, ex, "2026-11-20", "2026-11-18", True)
    assert not [f for f in r["findings"] if f["check"] == "OVERCLAIM"]
    assert next(x for x in r["lines"] if x["id"] == "FRM")["approved_pct"] == 62


def test_eval_gate_passes_and_fails_when_a_check_is_off():
    assert evals.run()["passed"]
    off = evals.run(frozenset({"OVERCLAIM"}))
    assert not off["passed"]
    assert [d for d in off["defects"] if not d["detected"]][0]["check"] == "OVERCLAIM"
