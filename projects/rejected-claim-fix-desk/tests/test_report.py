"""What the page is told: the six answers, the visitor's change, the refusal, the counts."""

import json

import pytest

from claimfix.data import load_bills
from claimfix.report import Refused, run


def by_kind(report):
    return {r["kind"]: r for r in report["rows"]}


def test_two_of_six_go_alone():
    report = run({})
    rows = by_kind(report)
    assert sorted(k for k, r in rows.items() if r["answer"] == "alone") == [1, 4]
    assert rows[2]["answer"] == "too_few" and rows[2]["wrong"] == 0
    assert rows[6]["answer"] == "each" and rows[6]["upper"] < 0.02
    assert report["alone_count"] == 2


def test_the_one_with_most_hours_to_win_stays():
    rows = by_kind(run({}))
    most = max(rows.values(), key=lambda r: r["hours_by_hand"])
    assert most["answer"] != "alone"


def test_changing_who_checks_moves_hours_cost_and_wrong_bills():
    base, each = run({}), run({"1": "each"})
    assert each["alone_count"] == 1 and each["hours_alone"] < base["hours_alone"]
    assert by_kind(each)[1]["cost_per_bill"] > by_kind(base)[1]["cost_per_bill"]
    assert each["wrong_per_week"] < base["wrong_per_week"]


def test_one_in_ten_only_finds_out_sooner():
    row = by_kind(run({"1": "tenth"}))[1]
    assert row["wrong_per_week"] > 0 and row["weeks_to_notice"] >= 1


@pytest.mark.parametrize("mode", ["none", "tenth"])
def test_the_two_procedure_kind_never_goes_alone(mode):
    with pytest.raises(Refused, match="separate"):
        run({"6": mode})


@pytest.mark.parametrize("choices", [{"7": "none"}, {"1": "<script>"}, {"x": "each"}, [1]])
def test_bad_choices(choices):
    with pytest.raises(ValueError):
        run(choices)


def test_sixty_bills_counted_separately_from_the_rule():
    report = run({})
    checks, rule = report["bill_check"], report["rule_check"]
    assert checks["traps"] == 24 and checks["good"] == 36
    assert rule["simulated"] == 1000 and rule["bad"] == rule["good"] == 500


def test_no_name_birth_date_or_member_number_leaves_the_server():
    text = json.dumps(run({}), ensure_ascii=False).lower()
    for bill in load_bills():
        for part in bill["patient"]["name"].split():
            assert part.lower() not in text.split() and f" {part.lower()} " not in text
        assert bill["patient"]["name"].lower() not in text
        assert bill["patient"]["birth_date"] not in text
        cards = [r["text"] for r in bill["records"] if "Member number " in r["text"]]
        numbers = [bill["claim"]["member_no"]] + [t.split("Member number ")[1].split(".")[0] for t in cards]
        for number in numbers:
            assert number.lower() not in text
