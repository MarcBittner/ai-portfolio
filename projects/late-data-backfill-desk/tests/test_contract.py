import pytest

from backfill import data
from backfill.contract import DeskError
from backfill.desk import Desk


@pytest.fixture(scope="module")
def ws():
    return Desk().workspace()


def page(csv):
    return {"kind": "page_views", "csv": csv, "unit": "usd"}


def money(csv, unit="usd"):
    return {"kind": "ad_revenue", "csv": csv, "unit": unit}


def codes(check):
    return [f["code"] for f in check["findings"]]


def test_a_renamed_column_is_held_and_named(ws):
    check = ws.plan(page("event_id,visitor_id,page_id,event_time\nx1,v1,a01,2026-09-10 08:00:00"))["check"]
    assert check["held"] and codes(check) == ["COLUMN_MISSING"]
    assert "article_id" in check["findings"][0]["text"]


def test_unknown_columns_are_not_loaded(ws):
    csv = "event_id,visitor_id,article_id,event_time,email\nx1,v1,a01,2026-09-10 08:00:00,reader@mail.example"
    plan = ws.plan(page(csv))
    assert codes(plan["check"]) == ["COLUMN_NOT_LOADED"] and not plan["check"]["held"]
    ws.run()
    for (table,) in ws.con.execute("select distinct table_name from duckdb_columns() where column_name = 'email'").fetchall():
        raise AssertionError(table)


def test_bad_rows_are_set_aside_with_the_line_number(ws):
    csv = (
        "event_id,visitor_id,article_id,event_time\n"
        "x1,v1,a01,2026-09-10 08:00:00\n"
        "x2,v1,zz,2026-09-10 08:00:00\n"
        "x3,v1,a01,yesterday\n"
        ",v1,a01,2026-09-10 08:00:00\n"
        "x5,v1,a01,2027-01-01 08:00:00\n"
        "x1,v1,a01,2026-09-10 08:00:00\n"
    )
    check = ws.plan(page(csv))["check"]
    assert check["new"] == 1 and not check["held"]
    assert [(r["line"], r["code"]) for r in check["set_aside"]] == [
        (3, "ARTICLE_UNKNOWN"),
        (4, "TIME_UNREADABLE"),
        (5, "VALUE_MISSING"),
        (6, "OUTSIDE_WINDOW"),
    ]
    assert check["repeated"] == 1


def test_one_id_with_two_contents_in_one_file_is_held(ws):
    csv = "event_id,visitor_id,article_id,event_time\nx1,v1,a01,2026-09-10 08:00:00\nx1,v2,a01,2026-09-10 08:00:00"
    check = ws.plan(page(csv))["check"]
    assert check["held"] and codes(check) == ["ID_CONFLICT"]


def test_cents_are_held_until_somebody_says_so(ws):
    cents = data.samples()[3]
    check = ws.plan(cents)["check"]
    assert check["held"] and codes(check) == ["LOOKS_LIKE_CENTS"]
    with pytest.raises(DeskError):
        ws.run()
    fixed = ws.plan({**cents, "unit": "cents"})
    assert not fixed["check"]["held"] and fixed["steps"]


@pytest.mark.parametrize("value", ["-5", "nan", "inf", "1e999", "12,50", "abc"])
def test_revenue_must_be_a_plain_amount(ws, value):
    check = ws.plan(money(f'network,day,revenue\nBrightlane,2026-09-10,"{value}"\n'))["check"]
    assert check["set_aside"][0]["code"] in ("AMOUNT_UNREADABLE", "AMOUNT_NEGATIVE")


@pytest.mark.parametrize("csv", ["", "   ", "\n\n", "event_id,visitor_id,article_id,event_time\n", 'a"b\0,c'])
def test_files_without_rows_are_plain_errors(ws, csv):
    with pytest.raises(DeskError) as e:
        ws.plan(page(csv))
    assert "Traceback" not in str(e.value) and str(e.value)


def test_a_large_file_is_refused(ws):
    with pytest.raises(DeskError):
        ws.plan(page("event_id,visitor_id,article_id,event_time\n" + "x,v,a01,2026-09-10 08:00:00\n" * 40000))


def test_values_are_data_and_not_sql(ws):
    csv = "event_id,visitor_id,article_id,event_time\nx1,\"v'); drop table raw.page_views; --\",a01,2026-09-10 08:00:00"
    ws.plan(page(csv))
    ws.run()
    assert ws.prove()["plan"]["wrong_rows"] == 0


def test_the_sample_warehouse_has_the_size_the_readme_names():
    raw = data.warehouse()
    assert (len(raw["page_views"]), len(raw["signups"])) == (40_575, 330)


def test_a_time_before_the_calendar_is_set_aside(ws):
    csv = "event_id,visitor_id,article_id,event_time\nx1,v1,a01,0001-01-01T00:00:00+14:00"
    assert ws.plan(page(csv))["check"]["set_aside"][0]["code"] == "TIME_UNREADABLE"


def test_findings_count_in_plain_words(ws):
    csv = "event_id,visitor_id,article_id,event_time\nx1,v1,a01,2026-09-10 08:00:00\nx1,v2,a01,2026-09-10 08:00:00"
    assert ws.plan(page(csv))["check"]["findings"][0]["text"].startswith("1 ID comes with")
    assert "columns network, day are missing" in ws.plan(money("a,revenue\n1,2"))["check"]["findings"][0]["text"]


def test_a_column_named_twice_is_held(ws):
    csv = "event_id,event_id,visitor_id,article_id,event_time\nx1,x2,v1,a01,2026-09-10 08:00:00"
    check = ws.plan(page(csv))["check"]
    assert check["held"] and codes(check) == ["COLUMN_TWICE"]
