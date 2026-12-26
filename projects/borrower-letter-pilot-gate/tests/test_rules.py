"""Hand-worked cases for the reader, the clocks, the statistics, the money and the gate."""
from datetime import date

import pytest

from pilotgate import clocks, judge, reader
from pilotgate.sample import first_sheet, sample_letters


def letter(i, truth, text="x", s="held", clock=None, words=""):
    return {"id": i, "set": s, "truth": truth, "text": text, "clock": clock or ("" if truth == "general" else truth),
            "received": "2026-02-09", "words": words, "why": ""}


def ans(i, route, quote="x"):
    return {"id": i, "route": route, "quote": quote, "note": ""}


INPUTS = {"volume": 1000, "share_error": 4, "share_info": 3, "share_hardship": 3, "read_min": 6, "confirm_min": 2,
          "reroute_min": 10, "rate": 60, "miss_cost": 100, "running": 500, "sample_pct": 10, "tolerance_pct": 5}


# --- clocks -------------------------------------------------------------------------------------------------------

def test_five_business_days_skip_the_weekend_and_presidents_day():
    # Mon 9 Feb: Tue 10, Wed 11, Thu 12, Fri 13, (Sat, Sun, Mon 16 holiday), Tue 17
    assert clocks.add_business_days(date(2026, 2, 9), 5) == date(2026, 2, 17)


def test_a_holiday_on_saturday_is_kept_on_friday():
    # 4 July 2026 is a Saturday, observed Friday 3 July. Thu 2 July + 1 = Mon 6 July
    assert clocks.add_business_days(date(2026, 7, 2), 1) == date(2026, 7, 6)


def test_new_year_on_saturday_is_kept_in_the_old_year():
    # 1 January 2028 is a Saturday, observed Friday 31 December 2027
    assert clocks.add_business_days(date(2027, 12, 30), 1) == date(2028, 1, 3)


def test_clock_lengths_by_letter():
    due = {k: [d["days"] for d in clocks.deadlines(k, "2026-02-09")] for k in ("error", "payoff", "info", "owner")}
    assert due == {"error": [5, 30], "payoff": [5, 7], "info": [5, 30], "owner": [5, 10]}
    assert [d["days"] for d in clocks.deadlines("hardship", "2026-02-09")] == [5]
    assert clocks.deadlines("", "2026-02-09") == []


# --- phrase reader ------------------------------------------------------------------------------------------------

SHEET = {"cues": {"error": ["mistake"], "info": ["send me"], "hardship": ["lost my job"], "general": ["thank you"]},
         "definitions": {}, "unmatched_to_person": False, "two_routes_to_person": False}


def read(text, **kw):
    return reader.read_by_phrases({**SHEET, **kw}, [letter("1", "error", text)])[0]


def test_first_route_in_order_wins_and_the_quote_is_the_letters_own_words():
    a = read("Thank  You. There is a MISTAKE here.")
    assert (a["route"], a["quote"]) == ("error", "MISTAKE")


def test_whole_words_only():
    assert read("I was mistaken, sorry")["route"] == "general"


def test_nothing_matched_goes_to_ordinary_mail_until_the_net_is_on():
    assert read("My bank shows it left")["route"] == "general"
    assert read("My bank shows it left", unmatched_to_person=True)["route"] == "person"


def test_two_routes_go_to_a_person_only_when_asked():
    text = "Please send me the forms, I lost my job"
    assert read(text)["route"] == "info"
    assert read(text, two_routes_to_person=True)["route"] == "person"


def test_curly_quotes_match():
    s = {**SHEET, "cues": {**SHEET["cues"], "error": ["didn't"]}}
    assert reader.read_by_phrases(s, [letter("1", "error", "You didn’t post it")])[0]["quote"] == "didn’t"


# --- answers from a model or a paste -------------------------------------------------------------------------------

def test_an_answer_without_a_true_quote_is_sent_to_a_person():
    ls = [letter("1", "error", "The  fee is wrong"), letter("2", "info", "Who owns it"), letter("3", "info", "Hello"),
          letter("4", "info", "Hello")]
    raw = [{"id": "1", "route": "error", "quote": "fee is WRONG"}, {"id": "2", "route": "info", "quote": "owner please"},
           {"id": "3", "route": "approve loan", "quote": "Hello"}, {"id": "99", "route": "info", "quote": "x"}]
    out = {a["id"]: a for a in reader.check_answers(ls, raw)}
    assert out["1"]["route"] == "error"
    assert out["2"]["route"] == "person" and "not in the letter" in out["2"]["note"]
    assert out["3"]["route"] == "person" and "approve loan" in out["3"]["note"]
    assert out["4"]["route"] == "person" and "No answer" in out["4"]["note"]
    assert "99" not in out


def test_two_different_answers_for_one_letter_go_to_a_person():
    ls = [letter("1", "error", "The fee is wrong")]
    raw = [{"id": "1", "route": "error", "quote": "fee"}, {"id": "1", "route": "general", "quote": "The"}]
    assert reader.check_answers(ls, raw)[0]["route"] == "person"


def test_answers_parse_from_fenced_json_and_from_csv():
    j = 'Sure!\n```json\n[{"id":"1","route":"error","quote":"a, b"}]\n```'
    assert reader.parse_answers(j) == [{"id": "1", "route": "error", "quote": "a, b"}]
    assert reader.parse_answers('id,route,quote\n1,error,"a, b"') == [{"id": "1", "route": "error", "quote": "a, b"}]
    with pytest.raises(ValueError):
        reader.parse_answers("I could not do it")


# --- statistics ---------------------------------------------------------------------------------------------------

def test_upper_bound():
    # no miss in 10: 1 - 0.05 ** 0.1 = 0.2589.  one miss in 10 solves (1-p)^10 + 10p(1-p)^9 = 0.05: 0.3942
    assert judge.upper_bound(0, 10) == pytest.approx(0.2589, abs=1e-4)
    assert judge.upper_bound(1, 10) == pytest.approx(0.3942, abs=1e-4)
    assert judge.upper_bound(10, 10) == 1
    assert judge.upper_bound(0, 0) == 1


def test_letters_needed():
    assert judge.letters_needed(0, 0.05) == 59  # 0.95^58 = 0.0510, 0.95^59 = 0.0485
    assert judge.letters_needed(1, 0.05) == 93  # the textbook figure for one miss at 95/95


# --- outcomes, money and gate --------------------------------------------------------------------------------------

def held(errors=1, infos=1, hards=1, generals=1, miss=(), person=()):
    ls, an = [], []
    for truth, n in (("error", errors), ("info", infos), ("hardship", hards), ("general", generals)):
        for k in range(n):
            i = f"{truth}{k}"
            ls.append(letter(i, truth))
            an.append(ans(i, "general" if i in miss else "person" if i in person else truth))
    return ls, an


def test_outcomes():
    assert judge.outcome("error", "general") == "missed"
    assert judge.outcome("error", "info") == "wrong_desk"
    assert judge.outcome("general", "error") == "false_alarm"
    assert judge.outcome("general", "person") == "person"
    assert judge.outcome("info", "info") == "right"


def test_money_by_hand():
    # 1000 letters: 900 ordinary, 40 error, 30 info, 30 hardship. Today 1000 x 6 min = 100 h = $6,000.
    # Half of the notices of error are missed, half of the ordinary mail goes to a person.
    ls, an = held(errors=2, generals=2, miss=["error1"], person=["general1"])
    r = judge.judge(ls, an, INPUTS)
    assert r["today"] == {"hours": 100.0, "cost": 6000.0}
    m = {x["mode"]: x for x in r["modes"]}
    # hands off: clock letters filed right 20+30+30 = 80 x 2 min = 160; to a person 450 x 6 = 2700; filed ordinary 0
    assert m["hands_off"]["hours"] == pytest.approx(2860 / 60, abs=0.05)
    assert m["hands_off"]["missed"] == pytest.approx(20)
    assert m["hands_off"]["net"] == pytest.approx(6000 - 2860 - 500 - 20 * 100)
    # one in ten of the 470 filed as ordinary is read: 47 x 6 = 282 more minutes, and a tenth of the misses is caught
    assert m["sampling"]["net"] == pytest.approx(6000 - 3142 - 500 - 18 * 100)
    # shadow: a person still reads all 470: 2820 more minutes, nothing is missed
    assert m["shadow"]["net"] == pytest.approx(6000 - 5680 - 500)
    assert m["shadow"]["missed"] == 0


def test_a_missed_clock_letter_means_not_yet():
    r = judge.judge(*held(errors=4, infos=3, hards=3, generals=6, miss=["error0"]), INPUTS)
    assert r["gate"]["status"] == "not_yet"


def test_no_miss_in_ten_only_earns_a_shadow_run():
    r = judge.judge(*held(errors=4, infos=3, hards=3, generals=6), INPUTS)
    assert r["gate"]["status"] == "shadow"
    assert (r["need_total"], r["need_more"]) == (59, 49)
    # 100 clock letters a month over 21 working days: 49 / 4.76 = 10.3, so 11 days
    assert r["need_days"] == 11


def test_sixty_letters_without_a_miss_earn_release_and_one_miss_takes_it_back():
    assert judge.judge(*held(20, 20, 20, 5), INPUTS)["gate"]["status"] == "release"
    assert judge.judge(*held(20, 20, 20, 5, miss=["info3"]), INPUTS)["gate"]["status"] == "not_yet"


def test_safe_but_everything_goes_to_a_person_is_not_worth_building():
    ls, an = held(20, 20, 20, 5)
    an = [ans(a["id"], "person") for a in an]
    assert judge.judge(ls, an, INPUTS)["gate"]["status"] == "not_worth"


def test_a_letter_type_missing_from_the_held_back_set_cannot_be_judged():
    r = judge.judge(*held(5, 5, 0, 5), INPUTS)
    assert r["gate"]["status"] == "cannot" and "hardship" in r["gate"]["why"].lower()
    assert r["modes"] == []
    assert judge.judge([], [], INPUTS)["gate"]["status"] == "cannot"


# --- teaching and the sample's own story ----------------------------------------------------------------------------

def test_teaching_adds_the_words_and_drops_ordinary_wording_that_hid_a_clock_letter():
    ls = [letter("1", "error", "Thank you for looking at my tax bill", "practice", words="tax bill")]
    a = reader.read_by_phrases(SHEET, ls)
    sheet, changes = reader.teach(SHEET, ls, a)
    assert "tax bill" in sheet["cues"]["error"] and "thank you" not in sheet["cues"]["general"]
    assert len(changes) == 2
    assert reader.read_by_phrases(sheet, ls)[0]["route"] == "error"
    assert SHEET["cues"]["general"] == ["thank you"]


def test_teaching_never_uses_a_held_back_letter():
    ls = [letter("1", "error", "my tax bill", "held", words="tax bill")]
    assert reader.teach(SHEET, ls, [ans("1", "general", "")])[1] == []


def test_the_guided_path_on_the_sample():
    sheet, ls = first_sheet(), sample_letters()

    def run():
        a = reader.read_by_phrases(sheet, ls)
        return a, judge.judge(ls, a, INPUTS)

    a, r = run()
    assert r["gate"]["status"] == "not_yet" and (r["practice"]["missed"], r["held"]["missed"]) == (6, 7)
    sheet, _ = reader.teach(sheet, ls, a)
    a, r = run()
    assert (r["practice"]["missed"], r["held"]["missed"]) == (0, 7), "practice is learned by heart, unseen mail is not"
    sheet["unmatched_to_person"] = True
    a, r = run()
    assert r["held"]["missed"] == 3 and r["gate"]["status"] == "not_yet"
    ls = [{**x, "set": {"held": "practice", "reserve": "held"}.get(x["set"], x["set"])} for x in ls]
    a, r = run()
    assert (r["practice"]["missed"], r["held"]["n"]) == (3, 16)
    sheet, _ = reader.teach(sheet, ls, a)
    a, r = run()
    assert (r["held"]["missed"], r["need_more"]) == (0, 49) and r["gate"]["status"] == "shadow"


def test_sample_letters_are_sound():
    ls = sample_letters()
    assert len({x["id"] for x in ls}) == 48
    for x in ls:
        assert (x["truth"] == "general") == (x["clock"] == "")
        assert not x["words"] or x["words"].lower() in x["text"].lower()


def test_a_miss_you_already_know_about_blocks_even_a_clean_held_back_set():
    ls, an = held(4, 3, 3, 6)
    ls.append(letter("p1", "error", s="practice"))
    an.append(ans("p1", "general"))
    g = judge.judge(ls, an, INPUTS)["gate"]
    assert g["status"] == "not_yet" and "practice" in g["why"]


def test_letters_needed_is_the_smallest_number_that_passes():
    for k, tol in ((0, 0.01), (3, 0.05), (20, 0.1), (150, 0.02)):
        n = judge.letters_needed(k, tol)
        assert judge.upper_bound(k, n) <= tol + 1e-9 < judge.upper_bound(k, n - 1) + 1e-9
