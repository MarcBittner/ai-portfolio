from gap import draft
from gap.engine import BY_ID, SCENARIOS, assess, assess_control, priority, trigger


def test_every_control_has_frameworks_and_triggers():
    for c in BY_ID.values():
        assert c["frameworks"] and c["triggers"] and c["fix"]


def test_unrelated_change_triggers_nothing():
    assert trigger("Fix a typo in the onboarding guide.") == []


def test_short_terms_match_whole_words_only():
    assert "C19" not in [t["control"] for t in trigger("We are aiming to air the plan")]
    assert "C19" in [t["control"] for t in trigger("Add an AI helper")]


def test_status_rules():
    assert assess_control("C13").status == "missing"
    assert assess_control("C06").status == "partial"
    assert assess_control("C03").status == "stale"
    assert assess_control("C05").status == "exception"
    assert assess_control("C01").status == "covered"


def test_priority_matrix():
    assert priority("high", "missing") == "P1"
    assert priority("high", "partial") == "P2"
    assert priority("med", "missing") == "P2"
    assert priority("med", "partial") == "P3"
    assert priority("high", "covered") is None


def test_ai_scenario_has_ai_gaps_first():
    s = next(x for x in SCENARIOS if x["id"] == "s1")
    out = assess(s["text"])
    gaps = {f["control"]: f for f in out["findings"] if f["priority"]}
    assert {"C19", "C20", "C21"} <= set(gaps)
    assert gaps["C20"]["priority"] == "P1" and gaps["C20"]["due_days"] == 30
    assert out["findings"][0]["priority"] == "P1"
    assert "ISO 42001" in out["summary"]["by_framework"] and "AIUC-1" in out["summary"]["by_framework"]
    assert out["summary"]["gaps"] == sum(out["summary"]["by_priority"].values())


def _finding():
    return next(f for f in assess(SCENARIOS[0]["text"])["findings"] if f["control"] == "C20")


def test_draft_check_accepts_grounded_text():
    ok, _ = draft.verify_draft("Provider terms are missing [C20]. Legal should file the vendor assessment within 30 days.", _finding())
    assert ok


def test_draft_check_rejects_invented_figure_evidence_and_missing_citation():
    f = _finding()
    assert not draft.verify_draft("File the terms within 45 days [C20].", f)[0]
    assert not draft.verify_draft("See E07 for proof [C20].", f)[0]
    assert not draft.verify_draft("File the terms.", f)[0]


def test_draft_check_rejects_echo_of_the_input():
    f = _finding()
    assert not draft.verify_draft(draft.build_prompt(f)[1], f)[0]
