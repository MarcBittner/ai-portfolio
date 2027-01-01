import json

from buttonmove import check, data


def test_the_saved_cases_are_the_ones_the_script_makes():
    assert json.loads(data.CASES.read_text()) == data.written_cases()


def test_there_are_36_planted_and_24_harmless_days_in_two_halves():
    cases = check.cases()
    assert sum(bool(c["expect"]) for c in cases) == 36 and len(cases) == 60
    assert sum(c["half"] == "kept" for c in cases) == 30


def test_the_build_half_is_judged_right():
    for case in check.cases():
        if case["half"] == "build":
            found, refused = check.judge(case)
            assert found if case["expect"] else not refused, (case["id"], case["kind"])


def test_comparing_answers_to_messages_cannot_see_silence():
    for case in check.cases():
        if case["half"] == "build" and case["kind"] == "silent_before_move":
            assert not check.answers_differ(case)
