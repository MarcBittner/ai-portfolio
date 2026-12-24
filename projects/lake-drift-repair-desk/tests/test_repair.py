import pytest

from lakedesk import repair
from lakedesk.lake import LakeError, Table, footer

A = {"open": "open_a"}
NEW = "2027-03-02-18"


def failed(trial):
    return {c["id"] for c in trial["checks"] if c["ok"] is False}


def by_option(table, mapping):
    return {t["option"]: t for t in repair.trials(table, mapping)["options"]}


def test_values_not_names_choose_the_column(renamed):
    s = repair.suggest(renamed)["open"]
    assert s["winner"] == "open_a"
    assert [(c["column"], c["near"], c["of"]) for c in s["candidates"]] == [("open_a", 3, 3), ("open_b", 0, 3)]


def test_no_winner_when_two_columns_fit_equally(tiny):
    t = tiny([("site", "string"), ("x", "int"), ("y", "int")], [("A", 10, 11), ("B", 4, 4)], [("C", 20, 20)])
    assert repair.suggest(t)["open"]["winner"] is None


def test_rename_only_rewriting_the_new_files_passes(renamed):
    t = by_option(renamed, A)
    assert failed(t["rewrite"]) == set()
    # A rerun lands the same shape again on top of the old rows; a table rename blanks the two good runs and GovCloud.
    assert {"filled", "once", "next"} <= failed(t["rerun"])
    assert {"queries", "filled", "earlier", "next"} <= failed(t["change_table"])
    # Without the last run the newest is 12:00, 6 h 40 min old and inside the 8 hours; the next run breaks again.
    assert failed(t["hold"]) == {"next"}
    assert repair.trials(renamed, A)["advice"]["option"] == "rewrite"


def test_wrong_column_is_caught_by_the_values(renamed):
    assert failed(by_option(renamed, {"open": "open_b"})["rewrite"]) == {"values"}
    with pytest.raises(LakeError):
        repair.start(renamed, "rewrite", {"open": "open_b"})


def test_numbers_that_no_longer_fit_need_a_wider_table(tiny):
    big = 2_147_483_648
    t = tiny([("site", "string"), ("open", "bigint")], [("A", 10), ("B", big)], [("C", 20)])
    o = by_option(t, {})
    assert failed(o["change_table"]) == set()
    assert o["rewrite"]["set_aside"] == 1 and "once" in failed(o["rewrite"])
    assert repair.trials(t, {})["advice"]["option"] == "change_table"


def test_wide_type_with_small_numbers_still_prefers_no_rewrite(tiny):
    t = tiny([("site", "string"), ("open", "bigint")], [("A", 10), ("B", 4)], [("C", 20)])
    o = by_option(t, {})
    assert failed(o["change_table"]) == failed(o["rewrite"]) == set()
    advice = repair.trials(t, {})["advice"]
    assert advice["option"] == "change_table" and advice["alone"] is False


def test_added_column_may_run_without_a_person(tiny):
    t = tiny([("site", "string"), ("open", "int"), ("icu", "int")], [("A", 11, 1), ("B", 5, 1)], [("C", 19, 2)])
    advice = repair.trials(t, {})["advice"]
    assert advice["option"] == "change_table" and advice["alone"] is True


def test_dropped_column_leaves_only_holding_back(tiny):
    t = tiny([("site", "string")], [("A",), ("B",)], [("C",)])
    advice = repair.trials(t, {})["advice"]
    assert advice["option"] == "hold" and advice["stopgap"] is True
    repair.start(t, "hold", {})
    assert t.query("Total open")["rows"] == [[34]]


def test_text_that_is_not_a_number_is_set_aside_not_dropped(tiny):
    t = tiny([("site", "string"), ("open", "string")], [("A", "11"), ("B", "5")], [("C", "n/a")])
    trial = by_option(t, {})["rewrite"]
    assert trial["set_aside"] == 1
    with pytest.raises(LakeError, match="set aside"):
        repair.start(t, "rewrite", {})
    repair.start(t, "rewrite", {}, allow_set_aside=True)
    assert t.query("Total open")["rows"] == [[16]]
    assert t.set_aside() == [{"run": NEW, "row": {"site": "C", "open": "n/a"}, "why": "open: 'n/a' is not a valid int"}]


def test_repair_makes_the_answer_right_and_keeps_the_other_column(renamed):
    repair.start(renamed, "rewrite", A)
    assert renamed.query("Total open")["rows"] == [[35]]
    assert renamed.definition().types() == {"site": "string", "open": "int", "open_b": "int"}
    assert renamed.drift()["kind"] == "none"


def test_a_stopped_repair_changes_nothing_for_readers_and_resumes(renamed):
    before = renamed.pointer()
    repair.start(renamed, "rewrite", A, stop_during=2)
    j = renamed.journal()
    assert [f["state"] for f in j["files"]] == ["done", "started"]
    assert renamed.pointer() == before and renamed.query("Total open")["rows"] == [[None]]
    with pytest.raises(LakeError, match="unfinished"):
        repair.start(renamed, "rewrite", A)
    out = repair.resume(renamed)
    assert out == {"kept": 1, "written": 1}
    assert renamed.query("Total open")["rows"] == [[35]] and renamed.query("Sites")["rows"] == [[9]]


def test_resume_rewrites_a_finished_file_that_was_damaged(renamed):
    repair.start(renamed, "rewrite", A, stop_during=2)
    done = renamed.root / renamed.journal()["files"][0]["to"]
    done.write_bytes(done.read_bytes()[:-9])
    assert repair.resume(renamed) == {"kept": 0, "written": 2}
    assert renamed.query("Total open")["rows"] == [[35]]


def test_undo_puts_everything_back(renamed):
    before = (renamed.pointer(), renamed.tf())
    repair.start(renamed, "rewrite", A)
    repair.undo(renamed)
    assert (renamed.pointer(), renamed.tf()) == before and renamed.rule() is None


def test_the_landing_rule_takes_both_names_from_then_on(renamed, tmp_path):
    repair.start(renamed, "rewrite", A)
    renamed.land_rows([("site", "string"), ("open_a", "int"), ("open_b", "int")], [("A", 1, 30), ("B", 2, 40)])
    assert renamed.query("Total open")["rows"] == [[3]]
    renamed.land_rows([("site", "string"), ("open", "int")], [("A", 7), ("B", 2)])
    assert renamed.query("Total open")["rows"] == [[9]]


def test_sample_beds_repair_by_hand(lake, tmp_path):
    t = Table.from_sample(tmp_path, lake, "hospital_beds")
    divert, regions = list(t.queries)
    assert t.query(divert)["rows"] == []
    good = [r for r in t.pointer() if r not in t.drift()["runs"]]
    assert max(good) == "2027-03-02-06" and len(repair.only_runs(t, good).query(divert)["rows"]) == 8
    found = repair.suggest(t)["beds_available"]["candidates"]
    assert [(c["near"], c["of"]) for c in found] == [(80, 80), (0, 80)]
    mapping = {"beds_available": repair.suggest(t)["beds_available"]["winner"]}
    assert mapping == {"beds_available": "beds_available_staffed"}
    assert repair.trials(t, mapping)["advice"]["option"] == "rewrite"
    repair.start(t, "rewrite", mapping, stop_during=3)
    assert repair.resume(t) == {"kept": 2, "written": 2}
    assert len(t.query(divert)["rows"]) == 10
    assert t.query(regions)["rows"] == [["Coastal", 155], ["Highland", 153], ["Lake", 115], ["Plains", 160]]


def test_sample_requests_need_bigint(lake, tmp_path):
    t = Table.from_sample(tmp_path, lake, "resource_requests")
    r = repair.trials(t, {})
    assert r["advice"]["option"] == "change_table"
    # The last run holds 24 numbers from 2,147,483,643: five fit into a 32-bit int, 19 do not.
    assert next(o for o in r["options"] if o["option"] == "rewrite")["set_aside"] == 19
    repair.start(t, "change_table", {})
    assert t.definition().types()["request_id"] == "bigint"
    assert sum(row[1] for row in t.query(next(iter(t.queries)))["rows"]) == 8 * 24


def test_originals_are_never_touched(renamed):
    first = {p: footer(p) for paths in renamed.pointer().values() for p in paths}
    repair.start(renamed, "rewrite", A)
    assert {p: footer(p) for p in first} == first


ROWS = [("site", "string"), ("open_a", "string"), ("open_b", "int")], [("A", "7", 30), ("B", "full", 40)]


def test_undo_keeps_what_came_after_the_repair(renamed):
    repair.start(renamed, "rewrite", A)
    renamed.land_rows(*ROWS)
    assert [r["row"]["site"] for r in renamed.set_aside()] == ["B"]
    repair.undo(renamed)
    assert [r["row"]["site"] for r in renamed.set_aside()] == ["B"]


def test_undo_does_not_throw_away_a_later_edit(renamed):
    repair.start(renamed, "rewrite", A)
    renamed.write_tf(renamed.tf().replace('"8"', '"5"'))
    assert not repair.can_undo(renamed)
    with pytest.raises(LakeError, match="edited"):
        repair.undo(renamed)


def test_undo_of_held_runs_keeps_a_later_edit(renamed):
    repair.start(renamed, "hold", {})
    renamed.write_tf(renamed.tf().replace('"8"', '"5"'))
    repair.undo(renamed)
    assert NEW in renamed.pointer() and renamed.definition().freshness_hours == 5


def test_trying_before_matching_says_to_match_first(renamed):
    advice = repair.trials(renamed, {})["advice"]
    assert advice["option"] == "hold" and "match" in advice["why"]


def test_held_rows_are_not_called_delivered(renamed):
    once = next(c for c in by_option(renamed, A)["hold"]["checks"] if c["id"] == "once")
    assert once["detail"] == "6 rows in the runs that stay, 3 rows held back"


def test_a_wrong_match_is_named_in_the_advice(renamed):
    advice = repair.trials(renamed, {"open": "open_b"})["advice"]
    assert advice["option"] == "hold" and "open_b does not carry the earlier values of open" in advice["why"]
