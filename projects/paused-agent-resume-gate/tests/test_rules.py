"""Every expected verdict here was worked out by hand from the tool contract and the clock."""
import pytest

from resumegate.rules import Action, Approval, Attempt, Lookup, Tool, decide

DEDUPES = Tool("billing.credit", dedupes_by_key=True, key_hours=24)
LOOKUP = Tool("message.send", lookup=True, settle_minutes=5)
NEITHER = Tool("gift_card.load")
CALL = {"tool": "x", "amount_cents": 1800}
CHEAPER = {"tool": "x", "amount_cents": 900}
OK = Approval(CALL, at="2026-05-14T17:05", valid_hours=48)
TRIED = Attempt(at="2026-05-14T17:06")
NEXT_NOON = "2026-05-15T12:00"  # 18 h 54 min after the attempt


def verdict(tool, now=NEXT_NOON, **kw):
    fields = {"approval": OK, "current_call": CALL, "attempt": None, "receipt": None} | kw
    return decide(Action(**fields), tool, now).verdict


def test_never_attempted_and_unchanged_is_sent():
    assert verdict(DEDUPES) == "send"


def test_a_receipt_ends_it_even_when_the_records_changed_since():
    assert verdict(DEDUPES, receipt="r1", current_call=None) == "done"


def test_no_approval_or_changed_call_needs_a_person():
    assert verdict(DEDUPES, approval=None) == "reapprove"
    assert verdict(DEDUPES, current_call=CHEAPER) == "reapprove"


def test_nothing_is_owed_any_more():
    assert verdict(DEDUPES, current_call=None) == "withdraw"


@pytest.mark.parametrize("now,expected", [
    ("2026-05-16T17:04", "send"), ("2026-05-16T17:05", "reapprove"), ("2026-05-20T00:00", "reapprove")])
def test_approval_ends_exactly_at_its_limit(now, expected):
    assert verdict(DEDUPES, now=now) == expected


@pytest.mark.parametrize("now,expected", [
    ("2026-05-15T17:05", "resend_same_key"), ("2026-05-15T17:06", "ask_person")])
def test_same_key_is_only_safe_while_the_tool_remembers_it(now, expected):
    assert verdict(DEDUPES, now=now, attempt=TRIED) == expected


def test_uncertain_call_is_not_resent_when_the_approval_no_longer_covers_it():
    # If the first call never landed, a resend would pay the old amount.
    assert verdict(DEDUPES, attempt=TRIED, current_call=CHEAPER) == "ask_person"
    assert verdict(DEDUPES, attempt=TRIED, current_call=None) == "ask_person"
    short = Approval(CALL, at="2026-05-14T17:05", valid_hours=12)
    assert verdict(DEDUPES, attempt=TRIED, approval=short) == "ask_person"


def test_tool_without_key_or_lookup_always_goes_to_a_person():
    assert verdict(NEITHER, attempt=TRIED) == "ask_person"
    assert verdict(NEITHER) == "send"


def test_lookup_decides_before_anything_else():
    assert verdict(LOOKUP, attempt=TRIED) == "look_up"
    assert verdict(LOOKUP, attempt=TRIED, current_call=None) == "look_up"
    found = Attempt(TRIED.at, Lookup("found", NEXT_NOON))
    assert verdict(LOOKUP, attempt=found, current_call=None) == "adopt"


def test_missing_only_counts_once_the_call_has_had_time_to_land():
    early = Attempt(TRIED.at, Lookup("missing", "2026-05-14T17:08"))
    assert verdict(LOOKUP, now="2026-05-14T17:10", attempt=early) == "wait"
    assert verdict(LOOKUP, now="2026-05-14T17:11", attempt=early) == "look_up"
    late = Attempt(TRIED.at, Lookup("missing", "2026-05-14T17:11"))
    assert verdict(LOOKUP, now="2026-05-14T17:11", attempt=late) == "send"
    assert verdict(LOOKUP, attempt=late, current_call=CHEAPER) == "reapprove"


def test_dependent_action_waits_for_its_parent_and_falls_with_it():
    assert verdict(LOOKUP, parent="open") == "blocked"
    assert verdict(LOOKUP, parent="closed") == "withdraw"
    assert verdict(LOOKUP, parent="done") == "send"


def test_the_reason_names_what_changed():
    d = decide(Action(OK, CHEAPER), DEDUPES, NEXT_NOON)
    assert "amount_cents: 1800 to 900" in d.reason
