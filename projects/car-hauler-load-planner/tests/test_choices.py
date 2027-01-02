import time

import pytest

from haulplan import ask, board

BASE = {t["truck"]: t["places"] for t in board.shown("none")["plan"]}


def found(choice):
    picked = board.choices()[choice]
    return ask.answer(board.prepared(), BASE[picked["truck"]], picked["car"], board.TRUCK)


def test_the_small_car_fits_after_two_cars_move():
    answer = found("small")
    assert answer["fits"] and len(answer["moved"]) == 2
    assert "Yes." in board.shown("small")["answer"]["text"]


def test_the_electric_pickup_is_refused_for_the_rear_axles_and_a_thursday_car_opens_it():
    answer = found("pickup")
    assert (answer["fits"], answer["rule"]) == (False, "rear")
    assert answer["excess"] >= 900
    left = next(c for c in board.prepared()["cars"] if c["id"] == answer["leave"])
    assert (left["kind"], left["promised"]) == ("large SUV", "2027-01-07")


def test_the_tall_van_is_refused_because_an_earlier_dealers_car_would_be_stuck():
    answer = found("van")
    assert (answer["fits"], answer["rule"]) == (False, "order")
    left = next(c for c in board.prepared()["cars"] if c["id"] == answer["leave"])
    assert left["dealer"] == "S1"


@pytest.mark.parametrize("choice", ["small", "pickup", "van"])
def test_the_live_answer_and_the_day_worked_out_beforehand_agree(choice):
    saved = board.load(f"days/{choice}.json")
    planned = {t["truck"]: set(t["places"].values()) for t in saved["plan"]}
    live = {t["truck"]: set(t["places"].values()) for t in board.shown(choice)["plan"]}
    assert live == planned


@pytest.mark.parametrize("choice", ["small", "pickup", "van"])
def test_a_press_answers_in_under_a_second(choice):
    begun = time.perf_counter()
    found(choice)
    assert time.perf_counter() - begun < 1


def test_the_practice_numbers_in_the_readme_are_the_ones_counted():
    assert board.practice() == {"days": 30, "late": 167, "usual_late": 207, "no_better": 6, "loads": 180,
                                "refused": 124}
