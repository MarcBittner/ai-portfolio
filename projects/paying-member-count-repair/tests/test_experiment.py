from memberdesk import desk, experiment, generate


def test_the_size_is_planned_for_eighty_percent_power():
    assert experiment.planned_size() == 3841


def test_the_split_check_passes_and_cannot_see_the_fault():
    view = desk.Month(generate.month()).view("none")
    assert view["test"]["split"]["passes"]
    assert view["test"]["shown"]["verdict"] == "ship"


def test_only_a_repaired_count_stops_the_false_win():
    month = desk.Month(generate.month())
    assert month.view("chart")["test"]["shown"]["verdict"] == "ship"
    warehouse = month.view("warehouse")["test"]
    assert warehouse["shown"]["verdict"] == "ship" and warehouse["warehouse"]["verdict"] == "no difference"
    assert month.view("source")["test"]["shown"]["verdict"] == "no difference"


def test_people_are_counted_only_when_their_fourteen_days_are_over():
    assert experiment.days_over(first_seen_day=1, read_day=15)
    assert not experiment.days_over(first_seen_day=2, read_day=15)


def test_four_hundred_made_up_tests_give_two_kinds_of_fault():
    rows = {r["repair"]: r for r in experiment.four_hundred()}
    assert set(rows) == {"chart", "warehouse", "source"}
    for row in rows.values():
        assert row["of"] == 200 and 0 <= row["false_ship"] <= 200 and 0 <= row["missed"] <= 200
    assert rows["chart"]["false_ship"] > 10 * max(rows["source"]["false_ship"], 1)
    assert rows["source"]["missed"] > 0, "a test planned for 80 percent power misses some real gains"
    assert experiment.four_hundred() == experiment.four_hundred()
