import pytest

from provider_survivorship import engine
from provider_survivorship.data import LOADS, PROVIDERS, luhn_ok

QUILL, IBARRA, OKAFOR = (PROVIDERS[i][0] for i in (0, 1, 2))


def test_npi_check_digit():
    assert luhn_ok("1234567893")  # CMS worked example
    assert not luhn_ok("1234567890")


def test_stale_attestation_loses_to_a_fresher_roster():
    result = engine.run(LOADS[0])
    assert result["golden"][QUILL]["phone"]["source"] == "plan_roster"
    assert result["golden"][IBARRA]["phone"]["source"] == "attestation"


def test_change_closes_the_old_history_row():
    history = engine.lineage(engine.run(LOADS[1]), IBARRA, "license_status")["history"]
    assert [(h["value"], h["is_current"]) for h in history] == [("Active", False), ("Suspended", True)]
    assert history[0]["valid_to"] == history[1]["valid_from"]


def test_unchanged_values_do_not_add_versions():
    assert len(engine.lineage(engine.run(LOADS[2]), OKAFOR, "specialty")["history"]) == 1


def test_bad_file_is_held_whole_and_golden_keeps_its_values():
    result = engine.run(LOADS[2])
    held = [f for f in result["quality"] if f["status"] == "quarantined"]
    assert [f["file"] for f in held] == ["plan_roster_2026-12-09.csv"]
    assert not any(c["file_name"] == held[0]["file"] for c in result["candidates"])


def test_without_the_gate_the_bad_file_reaches_the_golden_record():
    good, bad = engine.run(LOADS[2]), engine.run(LOADS[2], gate=False)
    assert engine.changes(good, bad)


def test_rule_change_shows_what_would_move():
    rules = engine.rules_with_top({"phone": "registry"})
    moved = engine.changes(engine.run(LOADS[0]), engine.run(LOADS[0], rules))
    assert moved and {m["field"] for m in moved} == {"phone"}


def test_unknown_rule_is_refused():
    with pytest.raises(ValueError):
        engine.rules_with_top({"phone": "state_board"})
