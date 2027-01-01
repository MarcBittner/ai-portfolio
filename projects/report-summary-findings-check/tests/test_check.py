"""The hard rule: does the summary say what the findings say. Readings are written by hand here."""

import pytest

from summarycheck.check import check


def item(finding, organ, side="none", status="present", sizes=(), quote=""):
    return {"finding": finding, "organ": organ, "side": side, "status": status, "quote": quote,
            "sizes": [{"value": v, "unit": u, "when": w} for v, u, w in sizes]}


def run(findings, summary):
    result = check([(f"F{i}", items) for i, items in enumerate(findings)],
                   [(f"S{i}", items) for i, items in enumerate(summary)])
    return [r["type"] for r in result["remarks"]]


def test_other_side_is_stopped():
    assert run([[item("effusion", "pleura", "right")]], [[item("effusion", "pleura", "left")]]) == ["side"]


def test_absent_on_the_left_does_not_support_present_on_the_left():
    assert run([[item("fracture", "wrist", "left", "absent")]], [[item("fracture", "wrist", "left")]]) == ["unsupported"]


def test_no_left_fracture_beside_a_right_fracture_is_fine():
    findings = [[item("fracture", "wrist", "right")], [item("fracture", "wrist", "left", "absent")]]
    summary = [[item("fracture", "wrist", "right")], [item("fracture", "wrist", "left", "absent")]]
    assert run(findings, summary) == []


def test_bilateral_covers_both_sides_but_needs_both():
    both = [[item("effusion", "pleura", "both")]]
    assert run(both, [[item("effusion", "pleura", "left")]]) == []
    two = [[item("effusion", "pleura", "left")], [item("effusion", "pleura", "right")]]
    assert run(two, [[item("effusion", "pleura", "both")]]) == []
    assert run([[item("effusion", "pleura", "left")]], [[item("effusion", "pleura", "both")]]) == ["side"]


@pytest.mark.parametrize("value,unit,expected", [(8, "mm", []), (0.8, "cm", []), (8, "cm", ["size"])])
def test_sizes_are_compared_in_millimetres(value, unit, expected):
    findings = [[item("nodule", "lung", "right", sizes=[(8, "mm", "now")])]]
    assert run(findings, [[item("nodule", "lung", "right", sizes=[(value, unit, "now")])]]) == expected


def test_the_old_size_stated_as_current_is_stopped():
    findings = [[item("nodule", "thyroid", "right", sizes=[(9, "mm", "now"), (6, "mm", "before")])]]
    assert run(findings, [[item("nodule", "thyroid", "right", sizes=[(6, "mm", "now")])]]) == ["size"]
    grown = item("nodule", "thyroid", "right", sizes=[(6, "mm", "before"), (9, "mm", "now")])
    assert run(findings, [[grown]]) == []


def test_cannot_be_excluded_is_not_a_finding():
    findings = [[item("haemorrhage", "brain", "left", "uncertain")]]
    assert run(findings, [[item("haemorrhage", "brain", "left")]]) == ["certainty"]
    assert run(findings, [[item("haemorrhage", "brain", "left", "uncertain")]]) == []


def test_something_no_finding_supports():
    assert run([[item("normal", "liver")]], [[item("cyst", "liver")]]) == ["unsupported"]


def test_urgent_finding_left_out_of_the_summary():
    findings = [[item("embolism", "pulmonary_artery", "right")], [item("atelectasis", "lung", "both")]]
    assert run(findings, [[item("atelectasis", "lung", "both")]]) == ["missing"]


def test_possible_or_absent_urgent_finding_need_not_be_repeated():
    assert run([[item("embolism", "pulmonary_artery", "right", "absent")]], []) == []
    assert run([[item("haemorrhage", "brain", "left", "uncertain")]], []) == []


def test_an_edited_sentence_nothing_could_read_is_not_passed():
    result = check([("The liver is normal.", [item("normal", "liver")])], [("Qqq zzz.", [])])
    assert [r["type"] for r in result["remarks"]] == ["unread"]


def test_follow_up_advice_makes_no_claim():
    result = check([("x", [])], [("Follow-up CT in 12 months.", [])])
    assert result["remarks"] == []


def test_a_size_the_reading_dropped_is_not_passed():
    result = check([("A 4 mm stone.", [item("stone", "kidney", sizes=[(4, "mm", "now")])])],
                   [("A 40 mm stone.", [item("stone", "kidney")])])
    assert "unread" in [r["type"] for r in result["remarks"]]
