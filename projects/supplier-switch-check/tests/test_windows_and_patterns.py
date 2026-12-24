from datetime import date, timedelta
from decimal import Decimal

import pytest
from helpers import job, made

from switchcheck.attributes import pattern_of
from switchcheck.compare import compare
from switchcheck.definitions import BadDefinition, Definition, choose

FETCHED = date(2026, 12, 15)


@pytest.mark.parametrize("version,first,last", [("v1", "2025-12-01", "2026-11-30"), ("v2", "2025-12-15", "2026-12-14")])
def test_both_ends_of_the_window_count(version, first, last):
    window = choose({"base": version, "edit": None}).window("main", FETCHED)
    assert (date.fromordinal(window.start).isoformat(), date.fromordinal(window.end).isoformat()) == (first, last)
    assert len(window.buckets) == 12
    before, after = ((date.fromisoformat(d) + timedelta(days=n)).isoformat() for d, n in ((first, -1), (last, 1)))
    records = [("2025-11-15", 1, "out", "FIRST"), (before, 100000, "in", "A"), (first, 1200, "in", "B"),
               (last, 2400, "in", "C"), (after, 100000, "in", "D")]
    side = made(records, definition=version)
    values = compare(job("A", side, side))["result"]["left"]["values"]
    assert values["average_income"]["value"] == "3.00" and values["months_with_income"]["value"] == "2"


def test_an_edited_definition_has_its_own_window_and_hash():
    v2 = choose({"base": "v2", "edit": None})
    edited = choose({"base": "v2", "edit": {"kind": "trailing_months", "months": 6, "min_history_days": 170}})
    assert date.fromordinal(edited.window("main", FETCHED).start) == date(2026, 6, 15)
    assert edited.hash != v2.hash != choose({"base": "v1", "edit": None}).hash
    assert edited.label("average_income") == "Average monthly income, 6 months"
    assert choose({"base": "v2", "edit": dict(v2.data["windows"]["main"])}).hash == v2.hash


def test_a_definition_that_is_not_understood_is_refused():
    data = choose({"base": "v2", "edit": None}).data
    with pytest.raises(BadDefinition):
        Definition({**data, "windows": {**data["windows"], "main": {"kind": "moon phases", "months": 2, "min_history_days": 1}}})
    with pytest.raises(BadDefinition):
        choose({"base": "../v2", "edit": None})


def every(start, step, n):
    return [(date.fromisoformat(start) + timedelta(days=step * i)) for i in range(n)]


@pytest.mark.parametrize("days,expected", [
    (every("2026-01-02", 7, 20), "weekly"),
    (every("2026-01-02", 14, 12), "every two weeks"),
    ([d - timedelta(days=d == date(2026, 7, 3)) for d in every("2026-01-02", 14, 16)], "every two weeks"),
    ([date(2026, m, d) for m in range(1, 9) for d in (1, 15)], "twice a month"),
    ([date(2026, 1, 30), date(2026, 2, 27), date(2026, 3, 31), date(2026, 4, 30), date(2026, 5, 29)], "monthly"),
    ([date(2026, 1, 2), date(2026, 1, 6), date(2026, 2, 20), date(2026, 2, 28), date(2026, 5, 1)], "irregular"),
    (every("2026-01-02", 14, 2), "none"),
])
def test_pay_pattern(days, expected):
    pattern, why = pattern_of(d.toordinal() for d in days)
    assert pattern == expected and why


def test_ratio_is_capped_when_nothing_was_spent():
    side = made([("2025-11-15", 1, "out", "FIRST"), ("2026-02-02", 90000, "in", "PAY")])
    values = compare(job("A", side, side))["result"]["left"]["values"]
    assert (values["average_spending"]["value"], values["income_to_spending"]["value"]) == ("0.00", "99.00")


def test_days_below_zero_walks_back_from_the_closing_balance():
    account = {"id": "chk", "kind": "deposit", "name": "Checking", "mask": "1", "balance_cents": 1000}
    records = [("2025-11-15", 1, "out", "FIRST"), ("2026-12-01", 5000, "out", "RENT"), ("2026-12-04", 5500, "in", "PAY")]
    side = made(records, [account])
    assert compare(job("A", side, side))["result"]["left"]["values"]["days_below_zero"]["value"] == "3"
    blank = made(records, [{**account, "balance_cents": None}])
    result = compare(job("A", side, blank))["result"]
    assert result["right"]["values"]["days_below_zero"]["code"] == "no_balance" and result["right"]["answer"] == "none"


def test_refused_on_both_sides_for_another_reason_is_a_change():
    account = {"id": "chk", "kind": "deposit", "name": "Checking", "mask": "1", "balance_cents": 100}
    base = [("2025-11-15", 1, "out", "FIRST"), ("2026-12-10", 4000_000, "in", "BONUS")]
    poor = made([("2025-11-15", 1, "out", "FIRST"), ("2026-12-10", 10_000, "in", "BONUS")], [{**account, "balance_cents": 900_000}])
    result = compare(job("A", poor, made(base, [account])))["result"]
    assert (result["left"]["answer"], result["right"]["answer"]) == ("no", "no")
    assert (result["left"]["reasons"], result["right"]["reasons"]) == (["average_income"], ["average_income", "days_below_zero"])
    assert result["changed"] == "reason" and result["answer_causes"]


def test_blended_causes_reach_the_new_side_exactly():
    left = made([("2025-11-15", 1, "out", "FIRST"), ("2026-02-02", 90000, "in", "PAY")])
    right = made([("2025-11-15", 1, "out", "FIRST"), ("2026-02-02", 90000, "out", "PAY")])
    reply = compare(job("A", left, right, detail=True))
    assert reply["detail"]["explain"]["average_income"]["shares"] == [{"cause": "direction", "share": str(Decimal("-75.00"))}]
