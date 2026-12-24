"""The next visitor starts from one uncut service, whatever the last one left behind."""

import time

from sharedfate.lab.control import FORGET_AFTER, Lab, Slice


def lab(seen: float) -> Lab:
    made = Lab("postgresql://nowhere/x")
    made.status, made.seen = "ready", time.monotonic() - seen
    made.slices = [Slice(["claims"], ["w1"]), Slice(["notes"], ["w2"])]
    return made


def test_what_a_visitor_left_is_cleared_when_nobody_has_looked_for_a_while():
    assert lab(FORGET_AFTER + 1).left_behind()
    assert not lab(FORGET_AFTER - 5).left_behind()


def test_old_measurements_are_cleared_as_well_and_a_clean_lab_is_left_alone():
    one = lab(FORGET_AFTER + 1)
    one.slices = [Slice(["claims", "notes"], ["w1", "w2"])]
    assert not one.left_behind()
    one.last = {"area": "claims"}
    assert one.left_behind()
    one.forget()
    assert not one.left_behind()
