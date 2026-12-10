from delivery_board import board, evalrun, intake, note, tiers


def _status(reviewers=1, drop=frozenset()):
    return {m["key"]: m["status"] for m in board.forecast(reviewers, drop)}


def test_tier_rules():
    assert tiers.required([], 50, True)[0] == 1
    assert tiers.required([], 50, False)[0] == 2
    assert tiers.required(["integration", "money"])[0] == 3


def test_one_reviewer_misses_dates_and_more_reviewers_never_hurt():
    one = board.forecast(1)
    assert any(m["status"] == "late" for m in one)
    more = {m["key"]: m["forecast"] for m in board.forecast(3)}
    assert all(more[m["key"]] <= m["forecast"] for m in one)


def test_cutting_scope_never_moves_a_date_later():
    base = {m["key"]: m["forecast"] for m in board.forecast(1)}
    cut = board.forecast(1, frozenset({"CH-403"}))
    assert all(m["forecast"] <= base[m["key"]] for m in cut)


def test_under_reviewed_change_is_held():
    assert [c["id"] for c in board.blocked_releases()] == ["CH-408"]


def test_skipped_review_escapes_more():
    q = board.quality()
    assert q["skipped_review"]["escaped_per_100"] > q["full_review"]["escaped_per_100"]


def test_model_can_raise_but_not_lower():
    floor = intake.code_triage(intake.SAMPLES[3]["spec"])
    assert floor["tier"] == 3
    assert intake.merge(floor, {"tier": 1})["tier"] == 3
    low = intake.code_triage("Fix a typo, with a test.")
    assert intake.merge(low, {"tier": "T3", "reason": "x"})["tier"] == 3
    assert intake.merge(floor, "nonsense")["tier"] == 3


def test_note_checks():
    ms = board.forecast()
    cases = note.attacks(note.rules_note(ms, board.blocked_releases()), ms)
    assert [c["accepted"] for c in cases] == [True, False, False, False, False]


def test_eval_gate():
    result = evalrun.run()
    assert result["pass"]
    assert result["rows"][2]["too_low"] == 1
