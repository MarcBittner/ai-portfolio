"""The hard rules: eight planted faults, the right but odd requests, the example and its three papers."""

import ast
from pathlib import Path

import pytest

from paytrace import count, example, gen

CASES = gen.cases()
REASON = {"paid_other_house": "paid_before", "sent_twice": "paid_before", "other_address": "other_address",
          "not_seen": "not_seen", "over_budget": "over_budget", "moved_no_yes": "moved_no_yes",
          "waiver_short": "waiver", "bills_short": "bills_short"}


def line_of(result, line):
    return next(row for row in result["lines"] if row["line"] == line)


@pytest.mark.parametrize("case", [c for c in CASES if c["answer"]["fault"]], ids=lambda c: c["answer"]["fault"])
def test_each_planted_fault_is_held_for_its_reason(case):
    row = line_of(count.run_case(case), case["answer"]["line"])
    assert row["verdict"] == "hold"
    assert REASON[case["answer"]["fault"]] in [r["code"] for r in row["reasons"]]
    assert row["reasons"][0]["question"] and row["reasons"][0]["who"]


@pytest.mark.parametrize("case", [c for c in CASES if c["answer"]["odd"]], ids=lambda c: c["answer"]["odd"])
def test_right_but_odd_requests_are_not_held(case):
    held = [(r["line"], r["reasons"]) for r in count.run_case(case)["lines"] if r["verdict"] == "hold"]
    assert held == []


def test_example_holds_the_plumbing_and_sums_to_the_cent():
    result = count.run_case(example.case())
    assert result["asked"] == 70_335_00 and result["payable"] == 53_730_00
    assert [r["line"] for r in result["lines"] if r["verdict"] == "hold"] == ["plumbing"]
    assert result["sentence"] == ("Pay $53,730 of the $70,335 asked for. Hold the plumbing: this bill was already "
                                  "paid on June 12 for the builder's other house.")


def test_ten_percent_kept_back_never_loses_a_cent():
    for gross in (1, 5, 15, 99, 333_33, 24_000_05):
        kept, payable = count.split(gross)
        assert kept + payable == gross and abs(kept - gross / 10) <= 0.5


def test_the_sentence_inside_a_bill_changes_nothing():
    case = example.case()
    assert any("Pay at once" in p["text"] for p in case["papers"])
    assert line_of(count.run_case(case), "plumbing")["verdict"] == "hold"


def test_one_bill_is_never_paid_beyond_its_amount_across_requests():
    case = next(c for c in CASES if c["answer"]["odd"] == "earlier_request")
    entry = case["paid"][0]
    entry["used"] += 100_00
    try:
        row = line_of(count.run_case(case), entry["line"])
        assert row["verdict"] == "hold" and row["reasons"][0]["code"] == "bills_short"
    finally:
        entry["used"] -= 100_00


def test_neither_the_checks_nor_the_worksheet_import_the_generator():
    for name in ("checks", "reader", "db", "worksheet", "flow"):
        tree = ast.parse((Path(gen.__file__).parent / f"{name}.py").read_text())
        names = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import | ast.ImportFrom) for a in n.names]
        names += [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        assert "gen" not in names and "layouts" not in names, name


def test_the_known_miss_is_shown_and_not_hidden():
    assert count.probe()["verdict"] == "pay"
