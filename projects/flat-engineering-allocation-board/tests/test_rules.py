import pytest

from board import ai, allocation, standards


def plan(**moves):
    p = allocation.default_plan()
    p["people"].update(moves)
    return p


def row(result, key):
    return next(r for r in result["initiatives"] if r["id"] == key)


def test_base_plan_has_two_late_initiatives():
    f = allocation.forecast(plan())
    assert (f["on_track"], f["total"], f["idle_lanes"]) == (3, 5, 4)
    assert [r["id"] for r in f["initiatives"] if not r["on_track"]] == ["claims", "assist"]


def test_more_lanes_do_not_help_a_review_bound_team_but_a_reviewer_does():
    p = plan()
    base = row(allocation.forecast(p), "claims")
    p["lanes"]["claims"] = 8
    assert row(allocation.forecast(p), "claims")["weeks_needed"] == base["weeks_needed"]
    assert row(allocation.forecast(plan(Farah="claims")), "claims")["on_track"]


def test_lanes_help_when_reviewers_have_spare_hours_and_all_five_can_land():
    p = plan(Farah="claims")
    p["lanes"]["assist"] = 5
    assert allocation.forecast(p)["on_track"] == 5


def test_empty_initiative_never_finishes():
    r = row(allocation.forecast(plan(Ivo="quote")), "audit")
    assert r["weeks_needed"] is None and not r["on_track"] and r["lanes_fed"] == 0


@pytest.mark.parametrize("bad", [None, {}, {"people": {"Ada": "quote"}, "lanes": {}},
                                 {"people": {**allocation.PEOPLE, "Ada": ["x"]}, "lanes": {}},
                                 {"people": allocation.PEOPLE, "lanes": {**allocation.default_plan()["lanes"], "quote": 99}}])
def test_bad_plans_are_refused(bad):
    with pytest.raises(allocation.BadPlan):
        allocation.check_plan(bad)


def test_standards_and_cross_team_conflicts():
    r = standards.review(standards.CHANGES)
    assert [len(c["findings"]) for c in r["changes"]] == [0, 2, 0, 2]
    assert len(r["conflicts"]) == 2
    assert standards.conflicts([standards.CHANGES[0], standards.CHANGES[2]]) == []


def test_note_guard_rejects_figures_status_claims_and_vague_steps():
    f = ai.facts(allocation.forecast(plan()), standards.review(standards.CHANGES))
    good = "Next, move a reviewer onto Claims intake triage."
    assert ai.problem(good, f) == ""
    assert "short next step" in ai.problem("All is well.", f)
    assert "figure" in ai.problem("Next, add two reviewers to Claims intake triage.", f)
    assert "no late" in ai.problem("Next, hire reviewers.", f)
    assert "claim" in ai.problem("Next, Claims intake triage is on track.", f)


def test_note_keeps_computed_figures_and_appends_a_passing_next_step():
    f = ai.facts(allocation.forecast(plan()), standards.review(standards.CHANGES))
    good = "Next, move a reviewer onto Claims intake triage."
    note = ai.board_note(f, chat=lambda *a: (good, "test model"))
    assert note["text"] == f"{ai.template(f)} {good}" and "test model" in note["source"]
    assert ai.board_note(f, chat=lambda *a: ("We ship 100 things.", "m"))["source"].startswith("Plain")
