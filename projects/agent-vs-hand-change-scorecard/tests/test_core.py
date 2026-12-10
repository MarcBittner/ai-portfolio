from change_scorecard import data, evalrun, report
from change_scorecard.measure import bar_misses, measure, split_by_employment

CHANGES = data.build()
NOTE = report.rules_note(CHANGES)


def test_default_quarter_matches_planted_effects():
    assert {a.key: measure(a.key, CHANGES)["verdict"] for a in data.AREAS} == {
        a.key: a.truth for a in data.AREAS
    }


def test_too_few_changes_gives_no_call_and_no_intervals():
    r = measure("reinstate", CHANGES)
    assert r["verdict"] == "TOO_LITTLE"
    assert "defect_gap_ci" not in r


def test_bar_misses_are_agent_written_untested_defects():
    rows = bar_misses("billing", CHANGES)
    assert rows
    assert all(c["agent"] and c["defect"] and not c["tests"] for c in rows)


def test_employment_split_covers_every_change():
    assert sum(r["n"] for r in split_by_employment(CHANGES)) == len(CHANGES)


def test_eval_gate_passes():
    assert evalrun.verdict_eval()["pass"]


def test_only_the_faithful_reply_is_accepted():
    assert [c["accepted"] for c in evalrun.attacks(NOTE)] == [True, False, False, False, False]


def test_reply_missing_a_field_is_rejected():
    out, problems = report.validate({"headline": "ok"}, NOTE)
    assert out is None and problems
