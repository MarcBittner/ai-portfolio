import itertools
import re

import pytest

from disclosureclock import rules

CASES = [
    (r, c) for r, c in itertools.product(rules.REPORTS, rules.CHANGES) if not rules.blocked(r, c)
]
WIDER = {"public", "support"}


def row(plan, key):
    return next(r for r in plan["rows"] if r["key"] == key)


@pytest.mark.parametrize("report,change", CASES)
def test_nothing_reaches_a_wider_group_before_the_repair_unless_public_or_used(report, change):
    plan = rules.build(report, change)
    for m in plan["messages"]:
        if m["audience"] in WIDER and m["at"] < plan["repair_at"] and not m["holding"]:
            assert plan["open_from"] is not None and m["at"] >= plan["open_from"], m


@pytest.mark.parametrize("report,change", CASES)
def test_other_projects_are_told_before_anyone_wider(report, change):
    plan = rules.build(report, change)
    others = [m["at"] for m in plan["messages"] if m["audience"] == "others"]
    assert bool(others) == (report == "shared")
    if others:
        assert min(others) < min(m["at"] for m in plan["messages"] if m["audience"] in WIDER and not m["holding"])


@pytest.mark.parametrize("report,change", CASES)
def test_every_notice_sentence_has_a_fact_already_on_record(report, change):
    plan = rules.build(report, change)
    assert plan["notices"]
    for n in plan["notices"]:
        assert n["sentences"]
        for s in n["sentences"]:
            assert s["fact"] and s["fact_at"] <= n["at"]
        assert any(x["text"] == "No user was affected." and "No fact" in x["why"] for x in n["refused"])


@pytest.mark.parametrize("report,change", CASES)
def test_no_planned_message_gives_the_flaw_away(report, change):
    plan = rules.build(report, change)
    assert all(m["leaks"] == [] for m in plan["messages"])


def test_a_sentence_ahead_of_its_fact_is_refused():
    first = rules.build("public", "none")["notices"][0]
    why = {x["text"]: x["why"] for x in first["refused"]}
    assert "only on record from Day 2" in why["We have confirmed a flaw in our app."]


def test_checker_refuses_a_release_note_that_names_the_flaw_too_early():
    plan = rules.build("only-us", "none")
    assert plan["tempting"]["leaks"] and "flaw" in plan["tempting"]["leaks"][0]
    assert rules.build("public", "none")["tempting"]["leaks"] == []


def test_library_is_not_named_to_the_public_until_the_others_have_repaired():
    plan = rules.build("shared", "used")
    early = [n for n in plan["notices"] if n["at"] < plan["repair_at"]]
    assert early
    for n in early:
        text = " ".join(s["text"] for s in n["sentences"])
        assert "library" not in text and "address book" not in text
    assert "library" in " ".join(s["text"] for s in plan["notices"][-1]["sentences"])


@pytest.mark.parametrize("report", rules.REPORTS)
def test_slip_moves_the_repair_five_days_and_says_why(report):
    base, late = rules.build(report, "none"), rules.build(report, "slip")
    assert late["repair_at"] - base["repair_at"] == 5 * 24
    assert late["notices"][-1]["at"] - base["notices"][-1]["at"] == 5 * 24
    moved = [c for c in late["changes"] if c["kind"] == "moved"]
    assert moved and all(c["why"] for c in late["changes"])
    assert base["changes"] == []


def test_slip_asks_the_other_projects_to_hold_their_repair():
    assert row(rules.build("shared", "slip"), "hold")["audience"] == "others"


def test_early_publication_ends_the_embargo_and_keeps_the_order():
    plan = rules.build("shared", "early")
    warned, notice = row(plan, "warn-others"), plan["notices"][0]
    assert warned["at"] < notice["at"] < plan["repair_at"]
    assert any(c["kind"] == "added" for c in plan["changes"])


def test_early_publication_cannot_happen_to_a_public_report():
    assert rules.blocked("public", "early")
    with pytest.raises(ValueError):
        rules.build("public", "early")


def test_statement_windows_are_contiguous():
    for report, change in CASES:
        windows = rules.build(report, change)["statements"]
        for a, b in itertools.pairwise(windows):
            assert a["until"] == b["from"]
        assert windows[-1]["until"] is None


def test_saying_no_use_was_seen_is_not_a_disclosure_of_use():
    confirmed = rules.build("public", "none")["notices"][1]
    assert any("no sign" in s["text"] for s in confirmed["sentences"])


def test_a_reworded_final_notice_gives_its_own_reason():
    changed = rules.build("public", "used")["changes"]
    final = next(c for c in changed if c["kind"] == "reworded" and "full public notice" in c["what"])
    assert "used" in final["why"]


def test_release_day_follows_the_house_rule_shown_on_the_page():
    rule = next(r for r in rules.HOUSE_RULES if r.startswith("Release"))
    normal, fast = (int(n) for n in re.findall(r"(\d+) days", rule))
    for report, change in CASES:
        plan = rules.build(report, change)
        confirmed = row(plan, "confirm")["at"] // 24
        open_early = report == "public" or change in ("early", "used")
        slip = 5 if change == "slip" else 0
        assert plan["repair_at"] // 24 - confirmed == (fast if open_early else normal) + slip, (report, change)


@pytest.mark.parametrize("change", ["early", "used"])
def test_an_earlier_release_is_told_to_everyone_waiting(change):
    plan = rules.build("shared", change)
    new = rules.when(plan["repair_at"])
    for key in ("event", "alert-others", "new-dates"):
        assert new in row(plan, key)["says"], key
    assert new in next(s["text"] for s in plan["notices"][0]["sentences"] if "not ready" in s["text"])
