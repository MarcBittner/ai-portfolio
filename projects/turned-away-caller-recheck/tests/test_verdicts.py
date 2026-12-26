"""Every expected verdict and date below is worked out by hand from the call and the statute."""
from datetime import date

import pytest

from recheck.calls import DESK
from recheck.judge import judge
from recheck.reader import read_with_rules

TODAY = date(2026, 12, 28)


def run(call_id, answers=None, as_of=TODAY, policy="ask"):
    call = DESK[call_id]
    return judge(call, read_with_rules(call), answers or {}, as_of, policy)


@pytest.mark.parametrize("call_id, verdict, due", [
    ("T-01", "callback", "2027-01-04"),   # Florida, before March 24, 2023: four years
    ("T-02", "callback", "2027-01-10"),   # Georgia city: six months of notice
    ("T-03", "callback", "2028-06-15"),   # 15 on June 14, 2024: turns 18 on June 15, 2026 at the earliest, plus 2 years
    ("T-04", "ask", "2026-12-28"),        # "about a year ago" straddles the one-year limit
    ("T-05", "callback", "2027-09-03"),   # California: 40 percent is no bar
    ("T-06", "declined", None),
    ("T-07", "declined", None),
    ("T-08", "declined", None),
    ("T-09", "callback", "2027-02-10"),   # the former lawyer left
    ("T-10", "callback", "2027-02-02"),   # Tennessee law, not Florida's
    ("T-11", "lawyer", None),
    ("T-12", "declined", None),
    ("T-13", "callback", "2027-01-06"),   # 90 days from October 8, 2026
    ("T-14", "declined", None),
    ("T-15", "lawyer", None),             # six months ended October 20, 2026
    ("T-16", "ask", "2027-03-01"),        # the 2023 change falls inside March 2023
])
def test_desk_calls(call_id, verdict, due):
    got = run(call_id)
    assert (got["verdict"], got["due"]) == (verdict, due), got["why"]


def test_the_month_that_changed_the_law_is_split_on_the_right_day():
    open_part, closed_part = run("T-16")["branches"]
    assert (open_part["from"], open_part["to"], open_part["outcome"]) == ("2023-03-01", "2023-03-24", "callback")
    assert (closed_part["from"], closed_part["to"], closed_part["outcome"]) == ("2023-03-25", "2023-03-31", "declined")
    assert run("T-16")["ask"]["field"] == "when"


@pytest.mark.parametrize("day, verdict, due", [
    ("2023-03-24", "callback", "2027-03-24"),
    ("2023-03-25", "declined", None),
])
def test_an_exact_date_settles_it(day, verdict, due):
    got = run("T-16", {"when": day})
    assert (got["verdict"], got["due"]) == (verdict, due)


def test_answer_recovers_the_vague_fall():
    assert run("T-04", {"when": "2026-01-12"})["due"] == "2027-01-12"
    assert run("T-04", {"when": "2025-11-02"})["verdict"] == "declined"


def test_last_day_is_open_and_the_next_day_is_not():
    assert run("T-01", as_of=date(2027, 1, 4))["verdict"] == "callback"
    assert run("T-01", as_of=date(2027, 1, 5))["verdict"] == "declined"


def test_texas_city_may_shorten_the_notice():
    got = run("T-15", {"when": "2026-12-01"})
    assert got["verdict"] == "callback" and got["due_now"]


def test_unsure_calls_are_lost_when_the_turn_down_is_trusted():
    assert run("T-16", policy="trust")["verdict"] == "declined"


def paste(text, reason="too_old", state="", born=None):
    from recheck.calls import own_call
    return own_call(text, reason, state, born, TODAY)


def verdict(call, answers=None):
    return judge(call, read_with_rules(call), answers or {}, TODAY)


def test_a_turn_down_never_rests_on_the_state_from_the_form():
    got = verdict(paste("C: The crash was June 1, 2024. I broke my arm.", state="TX", born=date(1980, 1, 1)))
    assert got["verdict"] == "ask" and got["ask"]["field"] == "where"


def test_a_turn_down_never_rests_on_an_age_nobody_gave():
    call = paste("C: I fell in a shop in Houston on June 1, 2024. I broke my arm.")
    assert verdict(call)["ask"]["field"] == "born"
    assert verdict(call, {"born": "1980-05-05"})["verdict"] == "declined"
    # 18 on March 1, 2025, plus two years
    assert verdict(call, {"born": "2007-03-01"})["due"] == "2027-03-01"


def test_an_age_that_leaves_the_birthday_open_is_asked():
    # 17 on June 1, 2024: the 18th birthday lies between June 2, 2024 and June 1, 2025
    got = verdict(paste("C: I fell in a shop in Houston on June 1, 2024. I was 17. I broke my arm."))
    assert got["verdict"] == "ask" and got["ask"]["field"] == "born"


def test_no_date_means_ask():
    got = verdict(paste("C: I was hit by a car in Miami and broke my leg."))
    assert got["verdict"] == "ask" and got["ask"]["field"] == "when"


def test_a_current_lawyer_ends_it_even_without_a_date():
    got = verdict(paste("C: A car hit me in Miami, I broke my leg. I have a lawyer already."))
    assert got["verdict"] == "declined"


def test_uncovered_state_goes_to_a_lawyer():
    got = verdict(paste("C: The crash was May 1, 2026 in Birmingham, Alabama. I broke my leg."))
    assert got["verdict"] == "lawyer"


def test_leap_day_uses_the_earlier_date():
    got = verdict(paste("C: The crash was February 29, 2024, in Brooklyn. I broke my leg.", born=date(1980, 1, 1)))
    assert got["due"] == "2027-02-28"


def test_public_owner_is_named_as_the_open_risk():
    got = run("T-05")
    assert any("owned" in line and "March 3, 2026" in line for line in got["also_ask"])


@pytest.mark.parametrize("extra", [
    "The other driver has a lawyer.",
    "I think I should have a lawyer.",
    "Do I need to have a lawyer first?",
    "I wish I had a lawyer.",
    "My neighbor says he has a lawyer who is good.",
    "He told the police it was my fault.",
    "The insurance said it was all my fault, which is a lie.",
    "It wasn't my fault.",
    "Nobody was hurt in the other car.",
    "I'm fine with a call back.",
    "Nobody was hurt but me.",
    "He was 80 percent at fault.",
    "I live in Tennessee.",
    "I had another crash in June 2019.",
])
def test_words_that_must_not_close_a_live_case(extra):
    got = verdict(paste(f"C: The crash was June 1, 2026 in Houston. I broke my arm.\nA: Anything else?\nC: {extra}",
                        born=date(1980, 1, 1)))
    assert got["verdict"] != "declined", got["why"]


@pytest.mark.parametrize("extra", ["The other driver has a lawyer.", "I'm fine with a call back.", "It wasn't my fault.",
                                   "He was 80 percent at fault.", "I live in Tennessee."])
def test_words_that_change_nothing(extra):
    got = verdict(paste(f"C: The crash was June 1, 2026 in Houston. I broke my arm.\nC: {extra}", born=date(1980, 1, 1)))
    assert (got["verdict"], got["due"]) == ("callback", "2028-06-01")


def test_reasons_carry_the_deadline_that_matters():
    assert "A city owns it" in run("T-02")["why"]
    assert "Tennessee gives 1 year" in run("T-10")["why"]
    assert "ended on March 3, 2025" in run("T-07")["why"]
    assert "due now" not in run("T-15")["why"]
    assert "March 1 to 24, 2023" in run("T-16")["why"]


def test_tennessee_public_limit_is_a_suit_not_a_notice():
    call = paste("C: A city bus hit me in Memphis on May 1, 2026. I broke my leg.")
    got = verdict(call)
    assert got["due"] == "2027-05-01" and "notice" not in got["why"]
    assert not any("owned" in line for line in run("T-04")["also_ask"])


@pytest.mark.parametrize("extra", [
    "C: I have a lawyer for my divorce.",
    "A: Do you have a lawyer?\nC: Yes, but he stopped answering, so he is gone.",
    "A: Has a lawyer ever helped you?\nC: Yes, years ago with a will.",
    "C: We have a lawyer in the family.",
    "C: My lawyer said he won't take it.",
    "C: My lawyer says he can't help me.",
    "C: I have a lawyer. He can't help me with this one.",
    "C: The cop thought it was my fault.",
    "C: They made it sound like it was my fault.",
    "C: It was my fault for not calling sooner.",
    "C: It was my fault, I waited too long to call.",
    "C: At first I thought it was my fault.",
    "C: I don't think it was my fault.",
    "C: The adjuster insists it was all my fault.",
    "C: It was all my fault. That is what the officer said.",
])
def test_a_half_said_lawyer_or_fault_is_asked_and_never_closes_the_case(extra):
    got = verdict(paste(f"C: The crash was June 1, 2026 in Houston. I broke my arm.\n{extra}", born=date(1980, 1, 1)))
    assert got["verdict"] in ("ask", "callback"), got["why"]


@pytest.mark.parametrize("extra", ["I was not hurt badly.", "I'm fine now.", "No injuries to the other driver.",
                                   "I wasn't hurt at first."])
def test_a_half_said_no_injury_is_asked(extra):
    got = verdict(paste(f"C: The crash was June 1, 2026 in Houston. {extra}", "no_injury", born=date(1980, 1, 1)))
    assert got["verdict"] == "ask" and got["ask"]["field"] == "hurt", got["why"]


@pytest.mark.parametrize("extra, code", [
    ("I have a lawyer.", "A lawyer has this case"), ("I already hired an attorney, he is slow.", "A lawyer has this case"),
    ("Yes, my attorney is handling it.", "A lawyer has this case"), ("It was completely my fault.", "caused it alone"),
    ("The crash was my fault.", "caused it alone"), ("Nobody was hurt.", "nobody was hurt")])
def test_a_plain_statement_still_closes_it(extra, code):
    got = verdict(paste(f"C: The crash was June 1, 2026 in Houston. {extra}", born=date(1980, 1, 1)))
    assert got["verdict"] == "declined" and code in got["why"]


def test_a_model_cannot_cut_the_not_out_of_a_sentence():
    from recheck.reader import check_reading, fill_gaps
    call = paste("C: The crash was June 1, 2026 in Houston. I broke my arm. I would not say it was my fault.",
                 born=date(1980, 1, 1))
    kept, _ = check_reading(call, [{"field": "fault", "line": 1, "quote": "it was my fault"}])
    assert judge(call, fill_gaps(call, kept), {}, TODAY)["verdict"] != "declined"


@pytest.mark.parametrize("day, expected", [("September 5, 2025", "lawyer"), ("September 5, 2024", "declined")])
def test_tennessee_crash_gets_a_second_year_when_the_other_driver_is_charged(day, expected):
    got = verdict(paste(f"C: The wreck was {day}, in Nashville. The other driver was charged. I hurt my neck.",
                        born=date(1980, 1, 1)))
    assert got["verdict"] == expected
    assert expected == "declined" or "criminal charge" in got["why"]
