from releasecheck import logs, releases


def test_the_numbers_come_from_the_inspect_logs():
    run = logs.load("claims-v3")
    assert run.accuracy == 0.85
    assert run.results["C41"] == {"exact_word": "00000"}
    assert run.answers["C41"] == "PAY"
    assert logs.load("claims-v4").accuracy == 0.88


def test_first_visit_stops_exactly_the_freight_release():
    report = releases.check({})
    assert [(r["client"], r["decision"]) for r in report["releases"]] == [
        ("claims", "stop"), ("letters", "grader not trusted"), ("parts", "release")]
    freight = report["releases"][0]
    assert (freight["points_old"], freight["points_new"]) == (85, 88)
    case = freight["open_case"]
    assert case["kind"] == "dangerous goods" and case["right"] == case["old_answer"] != case["new_answer"]


def test_the_stuck_case_failed_in_four_versions_while_other_things_changed():
    stuck = releases.check({})["stuck"]
    assert stuck["case"] == 41 and stuck["same_kind"] == [53, 70]
    assert [c["sections"] for c in stuck["changes"]] == [
        ["Reply format"], ["Money"], ["Dangerous goods", "Late notice"]]


def test_the_visitor_rule_moves_the_decision():
    parts = releases.check({"parts": {"may_break": 1}})["releases"][2]
    assert parts["decision"] == "stop" and len(parts["broke"]) == 2
    claims = releases.check({"claims": {"may_break": 20, "never": ""}})["releases"][0]
    assert claims["decision"] == "release"


def test_the_letter_tone_mark_is_left_out_and_said():
    letters = releases.check({})["releases"][1]
    assert letters["grader"]["tone"] == {"trusted": False, "agree": 20, "of": 40}
    assert letters["grader"]["facts"] == {"trusted": True, "agree": 40, "of": 40}
    assert (letters["points_old"], letters["points_new"]) == (67, 100)
    assert letters["decision"] == "grader not trusted" and "20 of 20" in letters["reason"]
