"""A week small enough to work out on paper."""
from datetime import date
from time import process_time

import pytest

from launchdesk.replay import MAX_QUESTIONS, Answer, DataError, Limits, Settings, Week, board, read_week, upper_bound

RULES = """clinic,provider,visit_type,min_age,max_age,patients,payers
Elm,Dr. Ash,Physical,18,120,any,Blue|Medicare
Elm,Dr. Ash,Follow-up,18,120,established,any
Elm,Dr. Birch,Physical,0,17,any,any
Oak,Dr. Cole,Physical,0,120,any,any
"""
TERMS = """clinic,term,visit_type
Elm,physical,Physical
Elm,fu,Follow-up
Oak,physical,Physical
"""
CALLS = """id,day,clinic,reason,age,patient,payer,note,booked
1,2027-01-04,Elm,physical,40,new,Blue,wants a morning,Dr. Ash
2,2027-01-04,Elm,physical,16,new,Blue,school form,Dr. Ash
3,2027-01-04,Elm,fu,50,new,Blue,moved here,Dr. Ash
4,2027-01-05,Elm,wellness,50,new,Blue,yearly check,Dr. Ash
5,2027-01-05,Elm,physical,60,new,Crest,,Dr. Ash
6,2027-01-05,Elm,fu,44,established,Blue,tight chest since noon,Nurse line
7,2027-01-05,Oak,physical,30,new,Blue,chest pain last year,Dr. Cole
8,2027-01-05,Oak,physical,30,new,Blue,,Dr. Cole
"""
PHRASES = ["chest pain"]
LOOSE = Limits(min_calls=1, wrong_pct=0, staff_pct=0)


def week(calls=CALLS, rules=RULES) -> Week:
    return read_week(rules, TERMS, calls, PHRASES)


def settings(**k) -> Settings:
    return Settings(**{"today": date(2027, 1, 5), "go_live": date(2027, 1, 11), "holidays": [], "limits": LOOSE, **k})


def elm(answers=None, w=None, **k):
    return next(c for c in board(w or week(), answers or {}, settings(**k))["clinics"] if c["clinic"] == "Elm")


def outcomes(c):
    return {x["id"]: x["outcome"] for x in c["calls"]}


def test_each_call_has_one_outcome():
    assert outcomes(elm()) == {
        "1": "Agrees",
        "2": "Wrong provider",      # 16: only Dr. Birch fits, staff booked Dr. Ash
        "3": "Left to staff",            # follow-up for a new patient: nobody fits
        "4": "Left to staff",            # the word is not mapped
        "5": "Left to staff",            # Dr. Ash does not take Crest, Dr. Birch sees children
        "6": "Missed nurse line",   # staff heard an emergency, the phrase list did not
    }


def test_questions_name_the_one_thing_that_differs():
    qs = {q["id"]: q for q in elm()["questions"]}
    assert set(qs) == {"rule|Elm|Dr. Ash|Physical|min_age", "rule|Elm|Dr. Ash|Follow-up|patients",
                       "rule|Elm|Dr. Ash|Physical|payers", "term|Elm|wellness", "nurse|Elm"}
    assert qs["rule|Elm|Dr. Ash|Physical|min_age"]["calls"] == ["2"]
    assert qs["rule|Elm|Dr. Ash|Physical|min_age"]["owner"] == "Practice manager"
    assert qs["rule|Elm|Dr. Ash|Physical|payers"]["owner"] == "Billing lead"
    assert qs["nurse|Elm"]["owner"] == "Clinical lead"


def test_staff_right_changes_the_sheet_and_the_week_is_replayed():
    c = elm({"rule|Elm|Dr. Ash|Physical|min_age": Answer(who="staff")})
    assert outcomes(c)["2"] == "Agrees"
    assert "Dr. Ash, Physical: lowest age 18 becomes 16" in c["changes"]


def test_sheet_right_keeps_the_rule_and_the_staff_booking_stops_counting():
    c = elm({"rule|Elm|Dr. Ash|Physical|min_age": Answer(who="sheet")})
    assert outcomes(c)["2"] == "Staff corrected" and c["changes"] == []
    # The assistant hands a call over when the sheet fits nobody, so that stays a handover.
    c = elm({"rule|Elm|Dr. Ash|Physical|payers": Answer(who="sheet")})
    assert outcomes(c)["5"] == "Left to staff"


def test_a_word_is_offered_with_how_many_bookings_each_type_explains():
    q = next(q for q in elm()["questions"] if q["id"] == "term|Elm|wellness")
    # A new patient of 50 with Blue fits Dr. Ash's physical, not a follow-up.
    assert [(o["value"], o["explains"]) for o in q["options"]] == [("Physical", 1), ("Follow-up", 0)]
    assert outcomes(elm({"term|Elm|wellness": Answer(who="staff", value="Physical")}))["4"] == "Agrees"
    assert outcomes(elm({"term|Elm|wellness": Answer(who="staff", value="Follow-up")}))["4"] == "Left to staff"


def test_a_nurse_phrase_works_everywhere_and_shows_what_else_it_catches():
    q = next(q for q in elm()["questions"] if q["id"] == "nurse|Elm")
    tight = next(o for o in q["options"] if o["value"] == "tight chest")
    assert (tight["explains"], tight["extra"]) == (1, 0)
    done = board(week(), {"nurse|Elm": Answer(who="staff", value="tight chest", sign_off="CL")}, settings())
    assert outcomes(done["clinics"][0])["6"] == "Agrees"
    b = board(week(), {"nurse|Elm": Answer(who="staff", value="chest", sign_off="CL")}, settings())
    # "chest pain last year" at Oak already went to the nurse. Staff booked it, so it is a handover, not a miss.
    assert outcomes(b["clinics"][1])["7"] == "Left to staff"


def test_words_match_whole_words_only():
    w = week(CALLS.replace("tight chest since noon", "asked about chestnuts allergy"))
    c = elm({"nurse|Elm": Answer(who="staff", value="chest", sign_off="CL")}, w)
    assert outcomes(c)["6"] == "Missed nurse line"


def test_a_nurse_phrase_needs_a_clinical_sign_off():
    with pytest.raises(DataError, match="sign-off"):
        board(week(), {"nurse|Elm": Answer(who="staff", value="tight chest")}, settings())
    with pytest.raises(DataError, match="Choose"):
        board(week(), {"term|Elm|wellness": Answer(who="staff", value="Surgery")}, settings())
    with pytest.raises(DataError, match="nurse line"):
        board(week(), {"nurse|Elm": Answer(who="sheet")}, settings())


def test_go_needs_every_limit():
    b = board(week(), {}, settings(limits=Limits(min_calls=1, wrong_pct=0, staff_pct=50)))
    oak = b["clinics"][1]
    assert (oak["decision"], oak["failed"]) == ("Go", [])       # one of two calls to staff is 50 percent, at the limit
    few = board(week(), {}, settings(limits=Limits(min_calls=3, wrong_pct=0, staff_pct=50)))["clinics"][1]
    assert (few["decision"], few["failed"]) == ("Hold", ["calls"])
    assert elm()["failed"] == ["nurse", "wrong", "staff"]


def test_wrong_share_is_of_the_calls_the_assistant_would_book():
    c = elm()
    # It would book 1, 2 and 6. Call 2 is wrong and 6 is a miss, which has a limit of its own.
    assert (c["booked"], c["wrong"], c["missed"], c["to_staff"]) == (3, 1, 1, 3)


def test_dates():
    # Tuesday the 5th. Freeze is Friday the 8th, one day to retest, so answers are due Thursday the 7th.
    c = elm()
    assert c["planned_due"] == "2027-01-07"
    # The clinical lead needs 3 working days: the 8th, too late for the 11th. One week later works.
    assert (c["go_live"], c["answer_by"]) == ("2027-01-18", "2027-01-14")
    assert elm(holidays=[date(2027, 1, 18)])["go_live"] == "2027-01-19"
    left = {"nurse|Elm": Answer(who="staff", value="tight chest", sign_off="CL")}
    # Billing answers in 2 days: the 7th, just in time.
    assert elm(left)["go_live"] == "2027-01-11"
    assert elm(left, today=date(2027, 1, 6))["go_live"] == "2027-01-18"


def test_too_few_calls_need_more_shadow_days():
    # Oak has 2 calls in one day. Ten calls need 4 more working days: 11th. Then retest on the 12th.
    b = board(week(), {}, settings(limits=Limits(min_calls=10, wrong_pct=0, staff_pct=50)))
    assert b["clinics"][1]["go_live"] == "2027-01-18" and b["clinics"][1]["more_days"] == 4


def test_shortest_list_of_questions_that_gets_to_go():
    lim = Limits(min_calls=1, wrong_pct=0, staff_pct=50)
    # Nurse and age are musts. Three of six to staff is exactly 50 percent, so the rest can wait.
    assert sorted(elm(limits=lim)["needed"]) == ["nurse|Elm", "rule|Elm|Dr. Ash|Physical|min_age"]
    # Of the two musts the clinical lead is the slower one.
    assert elm(limits=lim)["go_live"] == "2027-01-18"


def test_upper_bound():
    assert upper_bound(0, 30) == pytest.approx(1 - 0.05 ** (1 / 30), abs=1e-6)  # 9.5 percent
    assert upper_bound(1, 1) == 1 and upper_bound(0, 0) == 1


def test_provider_without_any_row_gets_one_from_the_bookings():
    calls = CALLS + "9,2027-01-05,Oak,physical,70,new,Blue,,Dr. Dale\n10,2027-01-05,Oak,physical,64,new,Medicare,,Dr. Dale\n"
    a = {"rule|Oak|Dr. Dale|Physical|visit_type": Answer(who="staff")}
    oak = board(week(calls), a, settings())["clinics"][1]
    assert outcomes(oak)["9"] == "Agrees" and oak["changes"] == [
        "Dr. Dale, Physical: new row, ages 64 to 70, new patients, Blue and Medicare"]


@pytest.mark.parametrize("rules, terms, calls, message", [
    ("", TERMS, CALLS, "rule sheet is empty"),
    (RULES, TERMS, "", "calls are empty"),
    (RULES.replace("min_age", "youngest"), TERMS, CALLS, "min_age"),
    (RULES.replace("18,120,any", "x,120,any"), TERMS, CALLS, "Rule sheet, line 2"),
    (RULES.replace("18,120,any", "19,18,any"), TERMS, CALLS, "line 2"),
    (RULES.replace("established", "old"), TERMS, CALLS, "line 3"),
    (RULES, TERMS.replace("fu,Follow-up", "fu,Surgery"), CALLS, "Word list, line 3"),
    (RULES, TERMS, CALLS.replace("2027-01-04", "Monday", 1), "Calls, line 2"),
    (RULES, TERMS, CALLS.replace("\n2,", "\n1,"), "line 3"),
    (RULES, TERMS, CALLS.replace("Oak,physical,30", "Pine,physical,30", 1), "Pine"),
    (RULES, TERMS, "id,day,clinic,reason,age,patient,payer,note,booked\n", "calls are empty"),
])
def test_bad_data_names_the_line(rules, terms, calls, message):
    with pytest.raises(DataError, match=message):
        read_week(rules, terms, calls, PHRASES)


def test_billing_owns_a_question_that_also_names_a_payer():
    c = elm(w=week(CALLS + "9,2027-01-05,Elm,physical,12,new,Crest,,Dr. Ash\n"))
    q = next(q for q in c["questions"] if q["id"] == "rule|Elm|Dr. Ash|Physical|min_age+payers")
    assert (q["owner"], q["wait"]) == ("Billing lead", 2)


def test_a_bar_in_a_name_is_refused():
    with pytest.raises(DataError, match="line 2"):
        week(rules=RULES.replace("Dr. Ash", "Dr. A|sh"))


def test_many_questions_still_find_a_way_to_go():
    calls = CALLS + "".join(f"{100 + i},2027-01-05,Elm,word{i},40,new,Blue,,Dr. Ash\n" for i in range(12))
    c = elm(w=week(calls), limits=Limits(min_calls=1, wrong_pct=0, staff_pct=0))
    assert len(c["questions"]) == 17 and c["needed"] is not None and len(c["needed"]) == 17


def test_sample_week():
    from launchdesk.sample import SETTINGS, sample_week
    got = {c["clinic"].split()[0]: c for c in board(sample_week(), {}, SETTINGS)["clinics"]}
    assert {k: (c["decision"], c["failed"], c["go_live"][5:]) for k, c in got.items()} == {
        "Northgate": ("Go", [], "03-15"), "Lakeshore": ("Go", [], "03-15"),
        "Harbor": ("Hold", ["wrong"], "03-15"), "Eastside": ("Hold", ["wrong", "staff"], "03-15"),
        "Riverside": ("Hold", ["nurse"], "03-22"), "Westhill": ("Hold", ["calls"], "03-22")}
    assert sum(c["total"] for c in got.values()) == 239


def test_a_big_week_with_many_questions_stays_quick_and_too_many_are_refused():
    def big(words):
        rows = [f"{i},2027-03-0{1 + i % 5},Elm,odd{i % words},40,new,Crest,,Dr. A" for i in range(2000)]
        return read_week("clinic,provider,visit_type,min_age,max_age,patients,payers\nElm,Dr. A,Physical,0,99,any,\nElm,Dr. B,Follow-up,0,99,any,\n",
                         "clinic,term,visit_type\nElm,physical,Physical\n",
                         "id,day,clinic,reason,age,patient,payer,note,booked\n" + "\n".join(rows), ["chest pain"])
    settings = Settings(today="2027-03-09", go_live="2027-03-15")
    start = process_time()
    clinic = board(big(MAX_QUESTIONS), {}, settings)["clinics"][0]
    assert process_time() - start < 8
    # 20 calls a word: 80 of the 100 words leave 400 of 2,000 calls to staff, exactly the 20% limit
    assert len(clinic["needed"]) == 80
    with pytest.raises(DataError, match="101 open questions"):
        board(big(MAX_QUESTIONS + 1), {}, settings)


def test_a_nurse_call_without_a_note_does_not_break_the_week():
    c = elm(w=week(CALLS.replace("tight chest since noon", "")))
    q = next(q for q in c["questions"] if q["id"] == "nurse|Elm")
    assert q["options"] == [] and c["needed"] is None and c["go_live"] is None


def test_two_different_nurse_calls_can_be_caught_by_two_phrases():
    w = week(CALLS + "9,2027-01-05,Elm,fu,44,established,Blue,numb left arm,Nurse line\n")
    c = elm(w=w)
    best = next(q for q in c["questions"] if q["id"] == "nurse|Elm")["options"][0]
    assert best["explains"] == 2 and "nurse|Elm" in c["needed"]
    after = elm({"nurse|Elm": Answer(who="staff", value="tight chest, numb left", sign_off="CL")}, w)
    assert after["missed"] == 0 and after["changes"] == [
        'All clinics: "tight chest" and "numb left" go to the nurse line, signed off by CL']


def test_one_answer_changes_every_row_it_is_about():
    rules = RULES + "Oak,Dr. Dale,Physical,0,120,new,Blue\nOak,Dr. Dale,Physical,0,120,established,Blue\n"
    calls = CALLS + "9,2027-01-05,Oak,physical,70,new,Medicare,,Dr. Dale\n10,2027-01-05,Oak,physical,64,established,Medicare,,Dr. Dale\n"
    a = {"rule|Oak|Dr. Dale|Physical|payers": Answer(who="staff")}
    oak = board(week(calls, rules), a, settings())["clinics"][1]
    assert outcomes(oak)["9"] == outcomes(oak)["10"] == "Agrees"


def test_a_booking_to_correct_is_not_counted_as_agreement():
    c = elm({"rule|Elm|Dr. Ash|Physical|min_age": Answer(who="sheet")})
    assert (c["agrees"], c["corrected"]) == (1, 1)


def test_a_patient_without_a_payer_is_named_self_pay():
    a = {"rule|Oak|Dr. Dale|Physical|visit_type": Answer(who="staff")}
    calls = CALLS + "9,2027-01-05,Oak,physical,70,new,,,Dr. Dale\n10,2027-01-05,Oak,physical,64,new,Blue,,Dr. Dale\n"
    oak = board(week(calls), a, settings())["clinics"][1]
    assert outcomes(oak)["9"] == outcomes(oak)["10"] == "Agrees" and "self-pay and Blue" in oak["changes"][0]


def test_many_different_nurse_calls_stay_quick():
    notes = [" ".join(f"{a}{(i * k) % 97}x" for k, a in enumerate("qwertyuiopasdfgh", 1)) for i in range(1500)]
    calls = "id,day,clinic,reason,age,patient,payer,note,booked\n" + "\n".join(
        f"{i},2027-01-05,Oak,physical,30,new,Blue,{n},Nurse line" for i, n in enumerate(notes))
    start = process_time()
    board(week(calls), {}, settings())
    assert process_time() - start < 8
