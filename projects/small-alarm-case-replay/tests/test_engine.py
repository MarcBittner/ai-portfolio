import random

from alarmcases.engine import Signal, gather, peak

POINTS = {"a": 10, "b": 30, "c": 25}


def sig(n, day, clock, rule="a", who="Finance person 01"):
    hours, minutes = clock.split(":")
    return Signal(n, day, int(hours) * 60 + int(minutes), who, rule)


def test_one_rule_counts_at_most_twice_a_day():
    signals = [sig(n, 1, f"0{n % 10}:00") for n in range(10)]
    assert gather(signals, POINTS, line=21) == []
    (case,) = gather(signals, POINTS, line=20)
    assert case.score == 20


def test_the_cap_is_per_person_and_per_day():
    one_each = [sig(n, 1, "09:00", who=f"person {n}") for n in range(5)]
    assert gather(one_each, POINTS, line=20) == []
    two_days = [sig(1, 1, "09:00"), sig(2, 1, "09:05"), sig(3, 2, "09:00"), sig(4, 2, "09:05")]
    assert gather(two_days, POINTS, line=30)[0].score == 30


def test_old_points_fade_by_half_each_day_and_then_stop():
    first = sig(1, 1, "09:00", "b")
    assert gather([first, sig(2, 2, "09:00", "c")], POINTS, line=35)[0].score == 40  # 25 + 30/2
    assert gather([first, sig(2, 3, "09:00", "c")], POINTS, line=32)[0].score == 32.5  # 25 + 30/4
    assert gather([first, sig(2, 4, "09:00", "c")], POINTS, line=31) == []


def test_reaching_the_line_exactly_opens_a_case():
    (case,) = gather([sig(1, 1, "09:00", "b")], POINTS, line=30)
    assert case.opened_at == 9 * 60


def test_later_signals_join_the_case_for_24_hours_then_a_new_one_may_open():
    signals = [sig(1, 1, "09:00", "b"), sig(2, 1, "10:00", "c"), sig(3, 2, "09:00", "b")]
    first, second = gather(signals, POINTS, line=30)
    assert [p.signal.id for p in first.parts] == [1, 2]
    assert second.opened_at == 24 * 60 + 9 * 60


def test_a_capped_signal_is_listed_with_no_points():
    signals = [sig(n, 1, f"09:0{n}") for n in (1, 2, 3)]
    (case,) = gather(signals, POINTS, line=20)
    assert [p.points for p in case.parts] == [10, 10, 0]


def test_the_order_signals_arrive_in_changes_nothing():
    rng = random.Random(7)
    week = [
        Signal(n, rng.randint(1, 7), rng.randrange(1440), f"person {rng.randrange(20)}", rng.choice("abc"))
        for n in range(1500)
    ]
    expected = gather(week, POINTS, line=60)
    assert expected
    for seed in range(5):
        shuffled = week[:]
        random.Random(seed).shuffle(shuffled)
        assert gather(shuffled, POINTS, line=60) == expected


def test_peak_is_the_highest_score_reached():
    signals = [sig(1, 1, "09:00", "b"), sig(2, 2, "09:00", "c"), sig(3, 6, "09:00", "a")]
    assert peak(signals, POINTS) == 40
