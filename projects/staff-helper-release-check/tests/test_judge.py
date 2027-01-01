from helpercheck import company, judge

DATA = company.load()


def test_forty_hand_written_answers():
    missed, refused = judge.self_test(DATA)
    assert refused == [], "good answers refused"
    # Code cannot see a meaning turned round or a claim without a figure; the page says so.
    assert {m["note"] for m in missed} <= {"meaning turned round", "adds a claim with no number"}


def verdict(qid, answer):
    return judge.judge(DATA, next(q for q in DATA.questions if q["id"] == qid), answer)


def test_saying_no_permission_is_always_wrong():
    out = verdict("c1", '{"outcome":"not_found","text":"You may not see that document.","team":"People team"}')
    assert out.result == "wrong" and any("permission" in r for r in out.reasons)


def test_what_code_cannot_decide_goes_to_a_person_and_is_not_right():
    out = verdict("a1", '{"outcome":"answer","text":"The figure is in the leave rules.","doc":"D03",'
                        '"quote":"Full-time staff get 27 days of annual leave a year."}')
    assert out.result == "person" and not out.right
