"""Each case was worked out by hand: bad days 30 Oct to 11 Nov, last loaded day 15 Nov."""

from datetime import date

import pytest

from backfill.reading import Col, Rel, Unreadable, read_select

FROM, TO, LAST = date(2026, 10, 30), date(2026, 11, 11), date(2026, 11, 15)


def wear():
    return Rel({
        "id": Col(), "clinic": Col(), "firmware": Col(), "month": Col(),
        "day": Col(span=(FROM, TO, "day")),
        "hours": Col(bad=True),
    })


def read(sql, **tables):
    tables = {"wear": wear(), "clinics": Rel({"clinic": Col(), "region": Col(), "opened": Col()}), **tables}
    return read_select(sql, lambda path: tables.get(path[-1]), LAST)


def span(sql, col="day", **tables):
    return read(sql, **tables).rel.cols[col].span


def test_a_passed_through_column_is_bad_and_its_neighbours_are_not():
    r = read("select id, day, hours * 2 as h, firmware from wear").rel
    assert [n for n, c in r.cols.items() if c.bad] == ["h"]
    assert r.cols["day"].span == (FROM, TO, "day")


def test_a_model_that_never_reads_the_column_is_clean():
    assert not read("select firmware, day, count(*) as n from wear group by 1, 2").rel.tainted


@pytest.mark.parametrize("sql", [
    "select id, day from wear where hours > 48",
    "select id, day from wear w join clinics c on w.clinic = c.clinic and w.hours > 48",
    "select day, count(*) n from wear group by day, hours",
    "select day, hours > 48 as long, count(*) n from wear group by all",
    "select day, clinic from wear group by all having avg(hours) > 3",
    "select id, day from wear qualify rank() over (partition by day order by hours) = 1",
    "select distinct day, hours from wear",
])
def test_a_decision_made_on_the_column_makes_every_output_row_suspect(sql):
    r = read(sql).rel
    assert r.row and all(c.bad for c in r.cols.values())


def test_a_rolling_window_carries_the_last_bad_day_forward():
    sql = "select day, sum(hours) over (partition by clinic order by day range between interval {} preceding and current row) s from wear"
    assert span(sql.format("2 day")) == (FROM, date(2026, 11, 13), "day")
    assert span(sql.format("1 week")) == (FROM, LAST, "day")  # 11 + 7 = 18 Nov, not loaded yet


def test_a_descending_or_following_window_reaches_backwards():
    back = (date(2026, 10, 28), TO, "day")
    assert span("select day, sum(hours) over (order by day range between current row and interval 2 day following) s from wear") == back
    assert span("select day, sum(hours) over (order by day desc range between interval 2 day preceding and current row) s from wear") == back


@pytest.mark.parametrize("over", [
    "sum(hours) over (order by day)",
    "sum(hours) over (order by day rows between 6 preceding and current row)",
    "lag(hours) over (partition by clinic order by day)",
])
def test_running_totals_row_counts_and_lag_stay_wrong_until_the_last_loaded_day(over):
    assert span(f"select day, {over} s from wear") == (FROM, LAST, "day")


def test_a_window_inside_one_day_does_not_spread():
    assert span("select day, avg(hours) over (partition by day) s from wear") == (FROM, TO, "day")


def test_a_window_without_a_date_order_loses_track_of_the_days():
    assert span("select day, avg(hours) over (partition by clinic) s from wear") is None


def test_a_clean_window_next_to_the_bad_column_does_not_spread_it():
    sql = "select day, hours, count(*) over (order by day) s from wear"
    assert span(sql) == (FROM, TO, "day")


def test_month_and_week_buckets_round_down():
    assert span("select date_trunc('month', day)::date m, sum(hours) h from wear group by 1", "m") == (
        date(2026, 10, 1), date(2026, 11, 1), "month")
    # 30 Oct 2026 is a Friday, 11 Nov a Wednesday
    assert span("select date_trunc('week', day) w, sum(hours) h from wear group by 1", "w") == (
        date(2026, 10, 26), date(2026, 11, 9), "week")


def test_the_window_is_applied_before_the_bucket():
    sql = """with r as (select day, sum(hours) over (order by day range between interval 27 day preceding and current row) s from wear)
             select date_trunc('month', day) m, max(s) s from r group by 1"""
    assert span(sql.replace("27", "2"), "m") == (date(2026, 10, 1), date(2026, 11, 1), "month")


def test_joins_keep_the_days_of_the_bad_side_only():
    r = read("select w.day, c.opened, w.hours from wear w join clinics c on c.clinic = w.clinic").rel
    assert r.cols["day"].span == (FROM, TO, "day") and r.cols["opened"].span is None


def test_a_calendar_joined_on_the_day_takes_over_the_days():
    cal = Rel({"d": Col()})
    assert span("select cal.d, sum(hours) h from cal left join wear on cal.d = wear.day group by 1", "d", cal=cal) == (FROM, TO, "day")


def test_two_bad_inputs_joined_on_an_id_lose_track_of_the_days():
    other = wear()
    assert span("select a.day, a.hours + b.hours h from wear a join other b on a.id = b.id", other=other) is None
    assert span("select a.day, a.hours + b.hours h from wear a join other b on a.id = b.id and a.day = b.day", other=other) == (FROM, TO, "day")


def test_a_bad_subquery_touches_every_row():
    r = read("select id, day from wear where day > (select avg(hours) from wear)").rel
    assert r.row and r.cols["day"].span is None


def test_one_row_per_clinic_may_come_from_any_day():
    r = read("select distinct on (clinic) clinic, day, hours from wear order by clinic, hours").rel
    assert r.row and r.cols["day"].span is None
    assert span("select distinct on (day) clinic, day, hours from wear order by day, hours") == (FROM, TO, "day")


def test_unions_star_and_ctes():
    r = read("with a as (select * exclude (firmware) from wear) select id, hours, day from a union all select id, 0, day from wear").rel
    assert r.cols["hours"].bad and not r.cols["id"].bad and r.cols["day"].span == (FROM, TO, "day")


def test_lookback_is_reported_for_clean_windows_too():
    r = read("select day, count(*) over (order by day range between interval 6 day preceding and current row) n from wear")
    assert r.lookback == 6


@pytest.mark.parametrize("sql", [
    "select payload:hours::int as h from wear",
    "delete from wear",
    "select 1; select 2",
    "with recursive r as (select 1 a union all select a + 1 from r) select * from r",
    "select nothing_like_this from wear",
    "select from where",
    "select columns('h.*') from wear",
])
def test_sql_it_cannot_follow_is_refused_rather_than_guessed(sql):
    with pytest.raises(Unreadable):
        read(sql)


def test_words_such_as_day_in_dateadd_are_not_columns():
    assert read("select dateadd(hour, 1, opened) x from clinics").rel.cols["x"].bad is False
