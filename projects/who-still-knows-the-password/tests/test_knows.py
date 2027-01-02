"""Who knows a shared password: the four traps and the cases the files cannot decide."""
from datetime import datetime

from whoknows import files, knows

TODAY = datetime(2026, 12, 18, 17, 0)


def verdict(person, item, f=None):
    return knows.verdict(f or files.load(), person, item, TODAY)


def test_sofia_still_knows_the_fax_password():
    v = verdict("p01", "L1")
    assert v.state == "read"
    assert v.read_at == datetime(2026, 3, 12, 10, 22)
    assert v.changed_at == datetime(2026, 1, 20, 9, 0)


def test_editing_a_note_is_not_a_password_change():
    f = files.load()
    assert any(e["type"] == 1101 and e["itemId"] == "L1" and e["date"].startswith("2026-09") for e in f.events)
    assert verdict("p01", "L1", f).state == "read"


def test_groups_edited_does_not_give_a_day_only_the_lists_do():
    v = verdict("p02", "L4")  # Marcus left Billing; the roster holds no date for it
    assert v.left == "between April 1 and July 1"


def test_a_password_shown_as_dots_was_still_filled_in():
    assert verdict("p02", "L3").state == "read"
    f = files.load()
    f.events = [e for e in f.events if e["memberId"] != "p02" or e["type"] == 1114]
    assert verdict("p02", "L3", f).state == "read"


def test_changed_after_they_left_does_not_count():
    assert verdict("p01", "L2").state == "no"  # read in February, changed in August
    assert verdict("p02", "L4").state == "no"


def test_old_password_replaced_before_they_joined_is_not_held_against_them():
    f = files.load()
    f.roster["p01"]["start_date"] = "2026-01-21"  # the day after the change
    f.events = [e for e in f.events if e["memberId"] != "p01"]
    f.roster["p01"]["team_changed"] = "2026-01-22"
    v = verdict("p01", "L1", f)
    assert v.changed_at == datetime(2026, 1, 20, 9, 0)  # only the present password is judged
    f.item("L1")["passwordHistory"] = [{"lastUsedDate": "2026-01-23T09:00:00"}]
    assert verdict("p01", "L1", f).state == "no"


def test_could_have_read_is_not_said_as_read():
    f = files.load()
    f.events = [e for e in f.events if e["memberId"] != "p01"]
    v = verdict("p01", "L1", f)
    assert v.state == "could"
    assert "could have read" in v.sentence and "read it on" not in v.sentence


def test_vendor_rule_makes_the_vault_date_too_old_to_trust():
    v = verdict("p03", "L5")
    assert v.state == "cannot"
    assert v.question.endswith("?") and v.ask == "Nadia"


def test_change_inside_the_unknown_window_cannot_be_told():
    f = files.load()
    f.item("L4")["passwordHistory"] = [{"lastUsedDate": "2026-05-15T09:00:00"}]
    v = verdict("p02", "L4", f)
    assert v.state == "cannot" and "between April 1 and July 1" in v.question


def test_log_that_begins_later_than_the_password_cannot_clear_an_unknown_team():
    f = files.load()
    f.item("L1")["passwordHistory"] = []  # set 2025-01-06, before the log starts
    f.roster["p03"].update(team="IT and security", team_changed="2026-02-01")
    f.reviews = []
    v = verdict("p03", "L1", f)
    assert v.state == "cannot"


def test_no_password_value_survives_the_load():
    raw = {"items": [{"id": "x", "login": {"username": "u", "password": "secret"},
                      "passwordHistory": [{"password": "old", "lastUsedDate": "2026-01-01T00:00:00"}]}]}
    assert "secret" not in str(files.scrub(raw)) and "'old'" not in str(files.scrub(raw))
