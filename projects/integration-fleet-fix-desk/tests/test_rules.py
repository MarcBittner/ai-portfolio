"""Cases small enough to work out by hand."""

import pytest

from fleetfix import config, engine, world
from fleetfix.config import ConfigError, parse_patch
from fleetfix.engine import File, Row
from fleetfix.ledger import Ledger

CSV = config.merge(world.PLATFORM, {"date_format": "MM/DD/YYYY"})
HEAD = "MEMBER_ID,PLAN,TIER,EFFECTIVE_DATE,END_DATE,PREMIUM\n"


def file(*rows, count=None, day="2026-12-22"):
    return File(f"f{day}", day, HEAD + "".join(r + "\n" for r in rows) + f"TRL,{len(rows) if count is None else count}\n")


def row(start="2026-03-01", tier="employee_only", plan="CORE", premium=2140, end=None):
    return Row(plan, tier, start, end, premium)


def test_a_row_is_read_into_the_shared_model():
    r = engine.read(CSV, file("A1,CORE,EE,03/01/2026,12/31/2026,21.40"))
    assert r.status == "ok"
    assert r.rows == {"A1": row(end="2026-12-31")}


@pytest.mark.parametrize(("line", "kind"), [
    ("A1,CORE,EE,13/01/2026,,21.40", "bad_date"),
    ("A1,CORE,EE,02/30/2026,,21.40", "bad_date"),
    ("A1,CORE,XX,03/01/2026,,21.40", "unknown_code"),
    ("A1,CORE,EE,03/01/2026,,21.4", "bad_amount"),
    ("A1,CORE,EE,03/01/2026,,-5", "bad_amount"),
    (",CORE,EE,03/01/2026,,21.40", "blank"),
    ("A1,CORE,EE", "short_row"),
])
def test_a_row_that_cannot_be_read_stops_the_file(line, kind):
    r = engine.read(CSV, file("B1,CORE,EE,03/01/2026,,21.40", line))
    assert (r.status, r.problem.kind, r.problem.line) == ("failed", kind, 3)


def test_trailer_must_match_and_must_exist():
    assert engine.read(CSV, file("A1,CORE,EE,03/01/2026,,21.40", count=9)).problem.kind == "trailer"
    cut = File("f", "2026-12-22", HEAD + "A1,CORE,EE,03/01/2026,,21.40\n")
    assert engine.read(CSV, cut).problem.kind == "trailer"
    assert engine.read(CSV, File("f", "2026-12-22", " \n")).problem.message == "The file is empty"


def test_swapped_dates_that_still_parse_are_held():
    # 1 March written day-first reads as 3 January: no error, wrong date for 2 of 2 people.
    known = {"A1": row(), "A2": row()}
    (r,) = engine.run(CSV, [file("A1,CORE,EE,01/03/2026,,21.40", "A2,CORE,EE,01/03/2026,,21.40")], known)
    assert (r.status, r.problem.kind) == ("held", "moved_dates")
    assert "2026-03-01 became 2026-01-03" in r.problem.message


def test_one_moved_date_in_ten_is_let_through():
    known = {f"A{i}": row("2026-01-01") for i in range(10)}
    lines = [f"A{i},CORE,EE,01/01/2026,,21.40" for i in range(9)] + ["A9,CORE,EE,02/01/2026,,21.40"]
    assert engine.run(CSV, [file(*lines)], known)[0].status == "ok"


def test_full_file_without_half_the_members_is_held_and_a_change_file_is_not():
    known = {"A1": row(), "A2": row()}
    f = file("A1,CORE,EE,03/01/2026,,21.40")
    assert engine.run(CSV, [f], known)[0].problem.kind == "missing_members"
    assert engine.run({**CSV, "mode": "changes"}, [f], known)[0].status == "ok"


def test_later_files_wait_behind_a_stopped_one():
    good = file("A1,CORE,EE,03/01/2026,,21.40")
    bad = file("A1,CORE,??,03/01/2026,,21.40", day="2026-12-21")
    assert [r.status for r in engine.run(CSV, [bad, good], {})] == ["failed"]


def test_two_headers_for_one_field_is_an_error_not_a_guess():
    cfg = config.merge(CSV, {"columns": {"tier": ["TIER", "PLAN"]}})
    assert engine.read(cfg, file("A1,CORE,EE,03/01/2026,,21.40")).problem.kind == "two_columns"


def test_layers_maps_merge_and_lists_replace():
    out = config.merge({"tiers": {"EE": "family"}, "date_format": "A"}, {"tiers": {"X": "employee_only"}, "date_format": ["B"]})
    assert out == {"tiers": {"EE": "family", "X": "employee_only"}, "date_format": ["B"]}


@pytest.mark.parametrize(("text", "says"), [
    ("", "empty"),
    ("date_format: [", "line 1"),
    ("date_format: MM/DD", "not a date format"),
    ("date_formt: MM/DD/YYYY", "not a setting"),
    ("- a", "must be settings"),
    ("tiers: {DP: spouse}", "tiers.DP"),
    ("checks: {max_moved_share: 3}", "max_moved_share"),
    ("tiers: {A: family, A: employee_only}", "twice"),
    ("tiers: {1: family}", "quotes around 1"),
    ("tiers: &a {A: family}\ncolumns: *a", "aliases"),
    ("[" * 3000, "nested"),
    ("x" * 5000, "4,000"),
    ("? [a]\n: b", "YAML"),
    ("date_format: []", "at least one"),
    ("positions: {tier: [4, 2]}", "start, end"),
])
def test_a_bad_edit_is_refused_in_words(text, says):
    with pytest.raises(ConfigError, match=says):
        parse_patch(text)


def test_codes_that_yaml_reads_as_yes_or_no_stay_codes():
    assert parse_patch("tiers: {NO: employee_only, Y: family}") == {"tiers": {"NO": "employee_only", "Y": "family"}}
    assert parse_patch("checks: {trailer_count: false}") == {"checks": {"trailer_count": False}}


@pytest.fixture
def ledger():
    x = Ledger()
    yield x
    x.close()


def test_loading_the_same_file_twice_changes_nothing(ledger):
    ledger.seed("i", {"A1": row()}, {"A1": "2026-12-20"})
    new = {"A1": row(plan="PLUS"), "A2": row()}
    assert ledger.load("i", "f", "2026-12-22", "changes", "v1", new) == {"already": False, "written": 2, "kept_newer": 0}
    assert ledger.load("i", "f", "2026-12-22", "changes", "v1", new) == {"already": True, "written": 0, "kept_newer": 0}


def test_an_older_file_never_overwrites_a_newer_row(ledger):
    ledger.seed("i", {"A1": row(plan="PLUS"), "A2": row()}, {"A1": "2026-12-22", "A2": "2026-12-20"})
    out = ledger.load("i", "f21", "2026-12-21", "changes", "v1", {"A1": row(plan="BASIC"), "A2": row(plan="BASIC")})
    assert out == {"already": False, "written": 1, "kept_newer": 1}
    assert {m: r.plan for m, r in ledger.rows("i").items()} == {"A1": "PLUS", "A2": "BASIC"}


def test_a_full_file_ends_cover_for_the_absent_and_a_change_file_does_not(ledger):
    ledger.seed("i", {"A1": row(), "A2": row()}, dict.fromkeys(("A1", "A2"), "2026-12-20"))
    ledger.load("i", "f1", "2026-12-21", "changes", "v1", {"A1": row()})
    assert ledger.rows("i")["A2"].end_date is None
    ledger.load("i", "f2", "2026-12-22", "full", "v1", {"A1": row()})
    assert ledger.rows("i")["A2"].end_date == "2026-12-22"
    assert ledger.rows("i")["A1"].end_date is None


def test_a_corrected_reading_of_the_same_file_replaces_the_wrong_one(ledger):
    ledger.load("i", "f", "2026-12-22", "full", "v1", {"A1": row("2026-01-03")})
    assert ledger.load("i", "f", "2026-12-22", "full", "v2", {"A1": row("2026-03-01")})["written"] == 1
    assert ledger.rows("i")["A1"].effective_date == "2026-03-01"


@pytest.mark.parametrize("patch", [
    {"date_format": "DD/MM/YYYY"},
    {"columns": {"tier": ["A", "B"]}, "mode": "full", "checks": {"trailer_count": True}},
    {"tiers": {"NO": "family"}},
])
def test_an_edit_shown_as_yaml_reads_back_the_same(patch):
    text = config.to_yaml(patch)
    assert not text.startswith("{") and parse_patch(text) == patch
