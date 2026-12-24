"""A six-table warehouse small enough to plan by hand."""
from datetime import date

import pytest

from switchoff import plan
from switchoff.files import FileError, load

CATALOG = """table,size_gb,area
stg.orders,0,Sales
dw.sales,0,Sales
mart.daily,0,Sales
mart.forgotten,0,Sales
mart.year_end,0,Finance
dw.stock,0,Stock
"""
JOBS = """-- job: load_sales | nightly
INSERT INTO dw.sales SELECT * FROM stg.orders;
-- job: build_daily | nightly
INSERT INTO mart.daily SELECT * FROM dw.sales;
-- job: build_forgotten | nightly
INSERT INTO mart.forgotten SELECT * FROM dw.sales;
-- job: build_year_end | nightly
INSERT INTO mart.year_end SELECT * FROM dw.sales;
"""
LOG = """month,who,kind,runs,statement
2025-12,Dashboard,reader,30,SELECT * FROM mart.daily
2026-01,Finance,reader,4,SELECT * FROM mart.year_end
2026-06,Stock app,reader,9,SELECT * FROM dw.stock
2026-12,Dashboard,reader,30,SELECT * FROM mart.daily
2026-12,Stock app,reader,9,SELECT * FROM dw.stock
2026-12,Row count monitor,system,31,SELECT COUNT(*) FROM mart.forgotten
"""
TERMS = dict(start=date(2027, 1, 4), renewal=date(2027, 3, 1), engineers=1, day_rate=1000, license=100000, new_monthly=0,
             compare_weeks=2, testing=0, months=0, stopped=(), owners={})


def estate(catalog=CATALOG, jobs=JOBS, log=LOG):
    return load(catalog, jobs, log)


def make(e=None, **kw):
    return plan.build(e or estate(), plan.Terms(**(TERMS | kw)))


def test_only_what_a_reader_needs_moves():
    p = make()
    assert p.fate["mart.forgotten"].move is False, "loaded each night, read by the monitor only"
    assert {t for t, f in p.fate.items() if f.move} == {"stg.orders", "dw.sales", "mart.daily", "mart.year_end", "dw.stock"}
    assert p.jobs_moving == {"load_sales", "build_daily", "build_year_end"}


def test_a_short_log_loses_what_is_read_once_a_year():
    p = make(months=3)
    assert not p.fate["mart.year_end"].move
    assert p.lost == {"mart.year_end": ["Finance"]}
    assert p.log_short and not make().log_short


def test_days_by_hand():
    # A table 0.5, a job 1, a reader 2. Everything a reader needs: 5 tables 2.5 + 3 jobs 3 + 3 readers 6 = 11.5 days.
    p = make()
    assert p.days == pytest.approx(11.5)
    # All: 6 tables 3 + 4 jobs 4 + 3 readers 6 = 13.
    assert p.everything.days == pytest.approx(13)
    # 11.5 working days from Monday 4 January end on Tuesday 19 January; two weeks of comparing end on 2 February.
    assert p.off == date(2027, 2, 2)


def test_testing_is_added_on_top():
    assert make(testing=30).days == pytest.approx(11.5 * 1.3)


def test_the_order_keeps_the_fewest_tables_on_both_sides():
    # Dashboard needs orders, sales, daily; Finance shares orders and sales; the stock app shares nothing.
    # Stock first or last never splits the two; any order that puts stock between them runs orders and sales twice for longer.
    p = make()
    names = [w.reader for w in p.waves]
    assert abs(names.index("Dashboard") - names.index("Finance")) == 1
    # Finance after Dashboard adds year_end .5 + job 1 + reader 2 = 3.5 days, with 2 tables on both sides.
    second = max((w for w in p.waves if w.reader != "Stock app"), key=lambda w: w.start)
    assert second.days == pytest.approx(3.5) and p.both_sides == pytest.approx(2 * 3.5 / 5)


def test_missing_the_date_costs_the_license():
    p = make(renewal=date(2027, 1, 20))
    assert not p.in_time and p.cost == pytest.approx(11500 + 100000)
    # 11.5 days with 2 people is 5.75 days: 11 January, compared by 25 January. Three: 3.83, so 7 and 21 January.
    # Four: 2.875, so 6 and 20 January, the day of the renewal itself, which is too late. Five: 2.3, the same day.
    # Six: 1.92, so 5 and 19 January.
    assert p.engineers_needed == 6
    assert make().in_time and make().cost == 11500


def test_off_on_the_day_of_the_renewal_is_too_late():
    assert not make(renewal=date(2027, 2, 2)).in_time and make(renewal=date(2027, 2, 3)).in_time


def test_a_table_that_fills_two_others_waits_for_both_owners():
    jobs = JOBS + "-- job: build_other | nightly\nINSERT INTO mart.other SELECT * FROM dw.sales;\n"
    p = make(estate(CATALOG + "mart.other,0,Sales\n", jobs), stopped=("Dashboard", "Finance"))
    assert p.fate["dw.sales"].follows == ["mart.daily", "mart.forgotten", "mart.other", "mart.year_end"]
    assert p.fate["dw.sales"].stopped == ["Dashboard", "Finance"]
    assert p.fate["mart.daily"].stopped == ["Dashboard"] and p.fate["mart.forgotten"].stopped == []


def test_no_team_is_big_enough_when_comparing_alone_is_too_long():
    assert make(renewal=date(2027, 1, 10)).engineers_needed is None


def test_an_owner_who_needs_it_brings_it_back_with_what_fills_it():
    p = make(owners={"mart.forgotten": "keep"})
    assert p.fate["mart.forgotten"].move and "build_forgotten" in p.jobs_moving
    assert p.days == pytest.approx(11.5 + 1.5)
    assert make().waiting == ["mart.forgotten"]
    assert make(owners={"mart.forgotten": "agreed"}).waiting == []


def test_a_stopped_report_stops_what_only_it_needs():
    p = make(stopped=("Finance",))
    assert not p.fate["mart.year_end"].move and p.fate["dw.sales"].move
    assert [w.reader for w in p.waves].count("Finance") == 0


def test_a_reader_we_cannot_see_through_makes_every_gap_a_question():
    p = make(estate(log=LOG + '2026-11,Analysts,reader,5,EXEC sp_executesql @q\n'))
    assert p.blind == {"Analysts": 1}
    assert p.fate["mart.forgotten"].ask == ["Analysts"]


def test_a_view_is_followed_to_its_tables():
    jobs = JOBS + "-- view\nCREATE VIEW mart.v AS SELECT * FROM mart.forgotten;\n"
    p = make(estate(jobs=jobs, log=LOG + "2026-12,Dashboard,reader,1,SELECT * FROM mart.v\n"))
    assert p.fate["mart.forgotten"].move
    # The view itself is a quarter of a day.
    assert p.days == pytest.approx(11.5 + 1.5 + .25)


def test_a_procedure_that_a_reader_calls_brings_its_tables():
    p = make(estate(log=LOG + "2026-12,Dashboard,reader,1,EXEC dbo.build_forgotten\n"))
    assert p.fate["mart.forgotten"].move


def test_a_circle_between_jobs_ends():
    jobs = JOBS + "-- job: fix_sales | nightly\nUPDATE s SET x = d.x FROM dw.sales s JOIN mart.daily d ON 1 = 1;\n"
    assert "fix_sales" in make(estate(jobs=jobs)).jobs_moving


@pytest.mark.parametrize("part, text, says", [
    ("catalog", "", "Tables: the first line must be table,size_gb,area"),
    ("catalog", "table,size_gb,area\ndw.a,big,X\n", "Tables, line 2: size_gb must be a number"),
    ("catalog", "table,size_gb,area\ndw.a,1,X\nDW.A,1,X\n", "Tables, line 3: dw.a is listed twice"),
    ("jobs", "SELECT 1", "Jobs: no line that starts with -- job: or -- view"),
    ("jobs", "-- job: a\nSELECT 1\n-- job: a\nSELECT 1", "Jobs, line 3: a is there twice"),
    ("log", "month,who\n", "Log: the first line must be month,who,kind,runs,statement"),
    ("log", "month,who,kind,runs,statement\n2026-13,A,reader,1,SELECT 1\n", "Log, line 2: month must look like 2026-03"),
    ("log", "month,who,kind,runs,statement\n2026-12,A,robot,1,SELECT 1\n", "Log, line 2: kind must be reader or system"),
    ("log", "month,who,kind,runs,statement\n2026-12,A,system,1,SELECT 1\n", "Log: no reader has run anything"),
])
def test_a_bad_file_says_where(part, text, says):
    with pytest.raises(FileError) as e:
        estate(**{part: text})
    assert any(says in p for p in e.value.problems), e.value.problems
