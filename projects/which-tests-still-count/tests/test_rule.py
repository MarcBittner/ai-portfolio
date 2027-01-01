import sys

from stillcounts import check, count, fingerprint

ALL = set(range(1, 21))


def prog(built, n):
    return fingerprint.load(built / "cases" / str(n))


def differing(a, b):
    return {key.split(":")[1] for key in a.functions.keys() | b.functions.keys() if a.functions.get(key) != b.functions.get(key)}


def release(built):
    return fingerprint.load(built / "builds" / "b1228")


def stale(built, n):
    decision = check.decide(built / "cases" / str(n), check.records(built, "baseline"), built, gaps=False)
    return {r["test"] for r in decision["results"] if not r["counts"]}


def today(built):
    return check.step(built, "today")


def test_a_corrected_comment_or_layout_changes_no_fingerprint(built):
    for n in (1, 2, 3):
        assert differing(release(built), prog(built, n)) == set()
        assert prog(built, n).program == release(built).program
        assert stale(built, n) == set()


def test_a_header_number_changes_exactly_the_functions_that_use_it(built):
    assert differing(release(built), prog(built, 6)) == {"air_check", "flow_check", "pause_tick"}
    assert differing(release(built), prog(built, 4)) == {"overtemp_stop", "resume_run"}


def test_a_number_in_a_table_changes_the_function_that_looks_it_up(built):
    assert differing(release(built), prog(built, 7)) == {"heater_control"}
    assert differing(release(built), prog(built, 8)) == {"battery_minutes"}
    assert differing(release(built), prog(built, 9)) == {"alarm_raise"}


def test_a_result_dated_after_the_change_but_run_on_the_older_build_does_not_count(built):
    nine = next(r for r in today(built)["results"] if r["test"] == 9)
    assert nine["day"] > "2026-12-10" > nine["built_on"]
    assert not nine["counts"] and nine["passed"]


def test_a_result_older_than_a_comment_edit_of_its_file_still_counts(built):
    assert next(r for r in today(built)["results"] if r["test"] == 14)["counts"]


def test_an_edited_requirement_text_sends_its_result_back(built):
    assert stale(built, 15) == {14}
    assert stale(built, 16) == {9}


def test_a_loosened_test_and_a_new_name_send_results_back(built):
    assert stale(built, 17) == {5}
    assert stale(built, 20) >= {2, 17, 18, 19, 20}


def test_the_new_branch_is_found_although_its_function_is_tested(built):
    decision = today(built)
    three = next(q for q in decision["requirements"] if q["id"] == "REQ-03")
    assert not three["stale"] and len(three["untested"]) == 6
    assert {r["test"] for r in decision["results"] if r["counts"]} >= {12, 15}
    assert decision["answer"] == "No. 2 of 16 are not proven."
    assert [p["requirement"] for p in decision["points"]] == ["REQ-02", "REQ-03"]


def test_the_missing_test_and_a_comment_leave_nothing_missing(built):
    for name in ("tested", "comment"):
        decision = check.step(built, name)
        assert decision["answer"] == "Nothing is missing. Now a person decides."
        assert decision["to_run"] == 0 and decision["total"] == 21


def test_the_shared_number_sends_some_results_back_and_keeps_others(built):
    decision = check.step(built, "number")
    assert 0 < decision["to_run"] < decision["total"] == 21
    assert decision["changed_functions"] == ["air_check", "flow_check", "pause_tick"]


def test_changed_compiler_options_send_everything_back(built):
    assert stale(built, 19) == ALL


def test_an_object_file_that_cannot_be_read_sends_everything_back(built, copy_of):
    folder = copy_of(built / "builds" / "b1228")
    obj = folder / "obj" / "line.o"
    obj.write_bytes(obj.read_bytes()[:200])
    decision = check.decide(folder, check.records(built, "tested"), built)
    assert decision["to_run"] == decision["total"]
    assert "Nothing is missing" not in decision["answer"] and "could not be read" in decision["answer"]


def test_a_missing_object_file_is_not_read_as_unchanged(built, copy_of):
    folder = copy_of(built / "builds" / "b1228")
    (folder / "obj" / "alarm.o").unlink()
    decision = check.decide(folder, check.records(built, "tested"), built)
    assert decision["to_run"] == decision["total"]


def test_the_checker_never_opens_the_list_made_by_hand(built):
    opened = []
    sys.addaudithook(lambda event, args: event == "open" and opened.append(str(args[0])))
    today(built)
    check.decide(built / "cases" / "6", check.records(built, "baseline"), built, gaps=False)
    assert opened and not [p for p in opened if "hand_list" in p]


def test_the_count_sets_the_two_kinds_of_error_apart_and_can_fail(built):
    result = count.count(built)
    assert result["cases"] == 24 and result["everything"] == 480
    assert result["cases_with_a_failure"] >= 8
    assert result["failed_not_called"] == []
    assert result["ours"] == sum(len(row["called"]) for row in result["rows"])
    # A hand list that asks for more than the tool found has to show up as a miss.
    wrong = count.compare({1, 2}, {3}, {3})
    assert wrong == {"still_counted": [3], "for_nothing": [1, 2], "failed_not_called": [3]}
