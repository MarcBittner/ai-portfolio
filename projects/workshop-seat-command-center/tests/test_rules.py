import re
from datetime import timedelta

import pytest

from workshopcc import access, provision, spend, store


def workshop(**kw):
    base = {
        "code": "LAB_JAN_EMEA",
        "region": "EU",
        "seats": {"Analyst": 60, "Data engineer": 50, "Admin": 2},
        "start": store.AS_OF + timedelta(days=4),
        "days": 1,
        "eu_attendees": True,
    }
    return provision.Workshop(**{**base, **kw})


def failed(db, ws):
    return [text for ok, text in provision.preflight(db, ws) if not ok]


def test_over_budget_until_the_runaway_warehouse_is_fixed():
    db = store.connect()
    assert any("budget" in t for t in failed(db, workshop()))
    spend.apply_fix(db)
    assert failed(db, workshop()) == []


def test_eu_attendees_cannot_use_the_us_account():
    db = store.connect()
    spend.apply_fix(db)
    assert any("region" in t for t in failed(db, workshop(region="US")))


@pytest.mark.parametrize("code", ["", "lab; DROP", "X", "LAB-1"])
def test_code_that_could_break_the_sql_is_refused(code):
    db = store.connect()
    spend.apply_fix(db)
    with pytest.raises(ValueError):
        provision.book(db, workshop(code=code))


def test_teardown_drops_everything_setup_creates():
    ws = workshop()
    created = set(
        re.findall(
            r"CREATE (USER|ROLE|DATABASE|WAREHOUSE|RESOURCE MONITOR) IF NOT EXISTS (\w+)",
            provision.setup_sql(ws),
        )
    )
    dropped = set(
        re.findall(
            r"DROP (USER|ROLE|DATABASE|WAREHOUSE|RESOURCE MONITOR) IF EXISTS (\w+)",
            provision.teardown_sql(ws),
        )
    )
    assert created == dropped
    assert sum(kind == "USER" for kind, _ in created) == 112


def test_booking_adds_to_the_forecast_once():
    db = store.connect()
    spend.apply_fix(db)
    before = {r["platform"]: r["forecast"] for r in spend.forecast(db)}
    provision.book(db, workshop())
    after = {r["platform"]: r["forecast"] for r in spend.forecast(db)}
    assert after["Snowflake"] - before["Snowflake"] == round(workshop().usd)
    with pytest.raises(ValueError):
        provision.book(db, workshop())


def test_investigation_names_the_runaway_warehouse():
    db = store.connect()
    assert spend.forensics(db)[0]["resource"] == store.SPIKE_RESOURCE


def test_access_findings_close_when_fixed():
    db = store.connect()
    found = access.findings(db)
    assert {g["rule"] for g in found} == {r[0] for r in access.RULES}
    access.mark_fixed(db, found)
    assert access.findings(db) == []
