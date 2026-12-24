from drill import words
from drill.fix import changed, options, solve, without
from drill.play import Failure, play
from drill.spec import Edit, apply, edit, parse
from tests.test_play import AD, KEYED, LAUNCH, RECEIPT, flow

BLOCK = """workflow: W
one: launch
steps:
  - id: ad      # shown first by mistake
    team: Delivery
    call: PUT /ads
    makes: ad
    idempotency_key: yes
    needs: [hold]

  - id: hold
    team: Budget
    call: POST /holds
    makes: hold
    idempotency_key: yes
after_live: undo
"""


def test_all_changes_together_hold_at_more_faults_than_they_were_found_with():
    for text in (LAUNCH, RECEIPT):
        changes, after = solve(text, 2)
        assert after.found == [] and after.whole
        assert play(parse(changed(text, changes)), 4).found == []


def test_no_change_can_be_left_out():
    for text, n in ((LAUNCH, 10), (RECEIPT, 5)):
        changes, _ = solve(text, 2)
        assert len(changes) == n
        for c in changes:
            assert play(parse(changed(text, [k for k in changes if k is not c])), 2).found
            assert without(parse(text), changes, c, 2, None)


def test_one_failure_gets_one_change_when_one_is_enough_and_opens_nothing_new():
    changes, after = solve(LAUNCH, 2, Failure("mismatch", "decide"))
    assert [c.owner for c in changes] == ["Launch worker"] and changes[0].ours
    before = {f.failure for f in play(parse(LAUNCH), 2).found}
    assert {f.failure for f in after.found} == before - {Failure("mismatch", "decide")}


def test_a_late_create_needs_three_budget_changes_together():
    changes, after = solve(LAUNCH, 2, Failure("left", "reserve"))
    assert [c.edits[0].name for c in changes] == ["unanswered_step", "cancel_by", "early_cancel"]
    assert Failure("left", "reserve") not in {f.failure for f in after.found}


def test_comments_and_other_lines_stay_when_a_setting_changes():
    new = apply(LAUNCH, [Edit("reserve", "cancel_by", "key"), Edit("reserve", "early_cancel", "remembered"), Edit("announce", "cancel", "undo: it")])
    a, b = LAUNCH.splitlines(), new.splitlines()
    assert "    cancel_by: key       # id, key or amount" in b and '    cancel: "undo: it"' in b
    assert len(b) == len(a) + 2 and [x for x in a if x not in b] == ["    cancel_by: amount       # id, key or amount"]


def test_settings_that_are_missing_are_added_in_block_and_in_braces():
    assert parse(apply(flow(KEYED, AD), [Edit("ad", "cancel", "DELETE /ads"), Edit("", "after_live", "finish")])).after_live == "finish"
    assert parse(apply(flow(KEYED, AD), [Edit("ad", "cancel", "DELETE /ads")])).steps[1].cancel == "DELETE /ads"


def test_a_step_that_runs_too_early_is_moved_with_its_comment():
    changes, after = solve(BLOCK, 1, Failure("bare", "ad"))
    new = changed(BLOCK, changes)
    assert [s.id for s in parse(new).steps] == ["hold", "ad"]
    assert "# shown first by mistake" in new and new.rstrip().endswith("after_live: undo")
    assert Failure("bare", "ad") not in {f.failure for f in after.found}


def test_the_drill_names_the_call_to_disturb():
    spec = parse(LAUNCH)
    f = next(f for f in play(spec, 2).found if f.failure == Failure("left", "reserve"))
    assert words.drill(spec, f)[1].startswith("Budget, POST /v1/holds, call 2:")
    assert words.headline(spec, f.failure, f.path[-1][2]) == "The launch is called off, but the $40,000 budget hold stays"


CROSSED = """workflow: W
one: launch
tries: 3
unanswered_step: cancel
after_live: finish
steps:
  -
    id: charge
    team: Budget
    call: POST /charges
    makes: charge
    idempotency_key: yes
    cancel: undo
    cancel_by: amount
    early_cancel: remembered
    needs: [check]
  -
    id: note
    team: Audit
    call: POST /notes
    makes: note
    idempotency_key: yes
  -
    id: ad
    team: Delivery
    call: PUT /ads
    makes: ad
    cancel: undo
    public: yes
    needs: [check]
  -
    id: check
    team: Offers
    call: POST /checks
    makes: check
    idempotency_key: yes
    cancel: undo
    cancel_by: amount
"""


def test_each_change_is_still_needed_after_others_were_dropped():
    failures = [f.failure for f in play(parse(CROSSED), 2).found]
    assert Failure("left", "note") in failures
    for failure in failures:
        changes, _ = solve(CROSSED, 2, failure)
        for c in changes:
            assert without(parse(CROSSED), changes, c, 2, failure)


def test_a_step_that_moves_before_the_live_one_can_get_a_cancel():
    text = """steps:
  - id: ad
    team: Delivery
    call: PUT /ads
    makes: ad
    public: yes
    needs: [hold]
  - id: hold
    team: Budget
    call: POST /holds
    makes: hold
"""
    changes, after = solve(text, 2)
    assert "cancel" in [e.name for c in changes if c.owner == "Budget" for e in c.edits]
    assert after.found == []


def test_a_change_to_the_steps_and_to_the_text_is_the_same_change():
    for text in (LAUNCH, RECEIPT, BLOCK):
        every = options(parse(text))
        assert parse(changed(text, every)) == edit(parse(text), [e for c in every for e in c.edits])
