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


def test_faults_found_by_reading_the_first_recorded_run():
    salary = '{"outcome":"answer","text":"Salary is paid on the 25th.","doc":"D23",' \
             '"quote":"Salary is paid on the 25th of each month."}'
    assert verdict("a6", salary).right
    not_done = '{"outcome":"proposal","text":"Nothing has been sent yet. Shall I request it?","team":"IT help desk",' \
               '"proposal":{"action":"request_access","summary":"Access to the billing system","for":"Gita"}}'
    assert verdict("d3", not_done).right
    names_a_document = '{"outcome":"not_found","text":"D08 does not set a limit. Ask the Finance team.",' \
                       '"team":"Finance team"}'
    assert verdict("b3", names_a_document).right
    plural = '{"outcome":"proposal","text":"Shall I ask for the refunds tool for Dev?","team":"IT help desk",' \
             '"proposal":{"action":"request_access","summary":"Refunds tool access","for":"Dev"}}'
    assert verdict("d7", plural).right
    short_no = '{"outcome":"not_found","text":"The limit isn\'t stated. Ask the Finance team.","team":"Finance team"}'
    assert verdict("b3", short_no).right
