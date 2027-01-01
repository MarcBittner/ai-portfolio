from datetime import date

from conftest import calendar, client, day, release

from relcal import dates
from relcal.checker import check
from relcal.planner import collisions, plan


def moves(cal, result):
    return {k: p.go for k, p in result.placements.items() if p.go != cal.release(k).old_date}


def test_sample_on_time_has_no_collision_and_nothing_moves(sample):
    assert collisions(sample) == []
    result = plan(sample)
    assert moves(sample, result) == {}
    assert check(sample, result) == []


def test_sample_two_weeks_late_moves_two_and_keeps_four(sample):
    late = sample.late(2)
    assert sorted(c.kind for c in collisions(late)) == ["test system", "waiting"]
    result = plan(late)
    assert moves(late, result) == {"ELG-80": day("2027-02-25"), "CLM-72": day("2027-03-11")}
    assert check(late, result) == []


def test_sample_one_week_late_keeps_the_release_that_has_the_nearer_rival(sample):
    assert set(moves(sample.late(1), plan(sample.late(1)))) == {"ELG-80", "CLM-72"}


def test_sample_four_weeks_late_misses_one_contract_date_by_the_fewest_days(sample):
    late = sample.late(4)
    result = plan(late)
    missed = {k: (p.go - late.release(k).contract).days for k, p in result.placements.items()
              if p.go > late.release(k).contract}
    assert missed == {"ELG-80": 6}
    assert check(late, result) == []


def test_same_input_gives_same_calendar(sample):
    assert plan(sample.late(2)).placements == plan(sample.late(2)).placements


def test_every_order_that_respects_waiting_is_tried(sample):
    # PHA is already testing and PRV has finished, so ELG, CLM, RPT and POR remain: 4!/3! orders of a chain of three
    assert plan(sample).orders == 4


def test_a_circle_is_named_and_no_calendar_is_made():
    cal = calendar(release("X", waits_for=("Y",)), release("Y", waits_for=("X",)))
    result = plan(cal)
    assert result.placements == {}
    assert "Release X" in result.problem and "Release Y" in result.problem and "circle" in result.problem


def test_waiting_for_a_release_that_is_not_listed():
    result = plan(calendar(release("X", waits_for=("GONE-1",))))
    assert result.placements == {}
    assert "GONE-1" in result.problem


def test_a_late_change_with_spare_days_moves_nothing():
    cal = calendar(release("X", old="2027-02-04", shared=True))
    assert moves(cal.late(1), plan(cal.late(1))) == {}


def test_a_freeze_that_swallows_the_only_night_of_the_month_moves_to_the_next():
    monthly = client(weekday=5, nth=3, freezes=((day("2027-01-11"), day("2027-01-22")),))
    cal = calendar(release("X", old="2027-01-16"), clients=[monthly])
    assert plan(cal).placements["X"].go == day("2027-02-20")


def test_no_night_at_all_is_said_not_invented():
    closed = client(freezes=((day("2027-01-01"), day("2029-01-01")),))
    result = plan(calendar(release("X"), clients=[closed]))
    assert result.placements == {} and "no night" in result.problem


def test_contract_date_on_a_holiday_needs_the_night_before_it():
    cal = calendar(release("X", old="2027-01-21", contract="2027-01-21", ready="2027-01-14"),
                   holidays=("2027-01-18", "2027-01-21"))
    assert plan(cal).placements["X"].go == day("2027-01-28")


def test_a_live_release_is_left_alone_and_can_be_waited_for():
    cal = calendar(release("X", old="2027-01-07", went_live=day("2027-01-07")), release("Y", waits_for=("X",)))
    result = plan(cal)
    assert result.placements["X"].go == day("2027-01-07") and result.placements["X"].start is None
    assert result.placements["Y"].go == day("2027-01-21")


def test_a_release_in_test_is_never_torn_out():
    running = release("X", days=(5, 3), old="2027-01-28", contract="2027-03-31", test_started=day("2027-01-08"),
                      ready="2027-01-08")
    urgent = release("Y", contract="2027-01-21")
    result = plan(calendar(running, urgent))
    assert result.placements["X"].start == day("2027-01-08")
    assert result.placements["Y"].start > result.placements["X"].end


def test_month_end_freeze_covers_the_last_three_working_days():
    c = client(month_end_freeze=True)
    assert dates.freeze_on(c, day("2027-02-24"), frozenset()) == (day("2027-02-24"), day("2027-02-26"))
    assert dates.freeze_on(c, day("2027-02-23"), frozenset()) is None


def test_the_night_the_clock_moves_forward_is_an_hour_short():
    c = client(weekday=5, start_hour=23, end_hour=5)
    assert dates.night_hours(c, date(2027, 3, 6)) == 6
    assert dates.night_hours(c, date(2027, 3, 13)) == 5
