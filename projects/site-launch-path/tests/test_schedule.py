from datetime import date, timedelta

from sitepath.schedule import forecast

TODAY = date(2026, 3, 1)


def t(key, days=5, done=False, expected=None, blocked=None):
    due = TODAY + timedelta(expected) if expected is not None else None
    return {"key": key, "days": days, "done": done, "expected": due, "blocked": blocked}


def test_longest_path_sets_the_date():
    tasks = [t("a", 2), t("b", 9), t("c", 1)]
    assert forecast(tasks, {"c": ["a", "b"]}, TODAY) == (TODAY + timedelta(10), ["b", "c"])


def test_outside_date_beats_the_planned_duration_but_not_a_rejection():
    assert forecast([t("p", 30, expected=4)], {}, TODAY)[0] == TODAY + timedelta(4)
    assert forecast([t("p", 30, expected=4, blocked="no")], {}, TODAY)[0] == TODAY + timedelta(30)


def test_finished_work_costs_nothing():
    assert forecast([t("a", done=True), t("b", 3)], {"b": ["a"]}, TODAY) == (TODAY + timedelta(3), ["b"])
