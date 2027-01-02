"""The three ways to close a shared login, and what each costs."""
import pytest

from whoknows import closing


def offboarded():
    office = closing.Office()
    office.offboard("p01")
    return office


def fax(office):
    return next(r for r in office.rows("p01") if r.get("login") == "L1")


def test_figures_of_the_three_choices():
    o = {c["id"]: c for c in offboarded().options("p01", "L1")}
    assert (o["now"]["open_hours"], o["now"]["interrupted"], o["now"]["still_know"]) == (0, 3, 0)
    assert (o["evening"]["open_hours"], o["evening"]["interrupted"], o["evening"]["still_know"]) == (2, 0, 0)
    assert (o["own"]["open_hours"], o["own"]["interrupted"]) == (72, 0)
    assert [o[k]["within_limit"] for k in ("now", "evening", "own")] == [True, True, False]
    assert o["own"]["next_leaver"] != o["now"]["next_leaver"]


def test_change_now_is_closed_after_the_read_back():
    office = offboarded()
    office.choose("p01", "L1", "now")
    assert fax(office)["word"] == "closed" and "5:15 PM" in fax(office)["detail"]


@pytest.mark.parametrize("choice,time", [("evening", "7:00 PM"), ("own", "December 21")])
def test_planned_is_never_closed(choice, time):
    office = offboarded()
    office.choose("p01", "L1", choice)
    assert fax(office)["word"] == "waiting" and time in fax(office)["detail"]


def test_choosing_twice_changes_the_password_once():
    office = offboarded()
    office.choose("p01", "L1", "now")
    office.choose("p01", "L1", "now")
    assert len([s for s in office.sent if s[0] == "vault-password"]) == 1


def test_nothing_to_choose_before_offboarding_or_on_a_closed_login():
    office = closing.Office()
    with pytest.raises(closing.Refused):
        office.choose("p01", "L1", "now")
    with pytest.raises(closing.Refused):
        offboarded().choose("p01", "L2", "now")


def test_after_the_change_the_row_no_longer_says_unchanged():
    office = offboarded()
    office.choose("p01", "L1", "now")
    row = fax(office)
    assert "has not been changed" not in row["detail"] + row["sentence"]
    assert any("2026-12-18" in e["line"] for e in row["evidence"])


def test_the_sentence_says_why_the_list_of_today_shows_nothing():
    assert "so the vault shows no access" in fax(offboarded())["sentence"]
