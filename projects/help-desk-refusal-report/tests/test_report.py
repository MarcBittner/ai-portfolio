import copy
import re

import pytest

from refusalreport import report, run, stats


def test_same_questions_and_setting_give_the_same_report_letter_by_letter():
    assert report.build("stricter") == report.build("stricter")
    assert report.build("stricter")["fingerprint"] != report.build("check")["fingerprint"]


def test_reports_on_different_questions_are_not_set_side_by_side():
    changed = copy.deepcopy(run.load_questions())
    changed[0]["wordings"]["plain"] = "What is on card 2210 today?"
    with pytest.raises(ValueError, match="different questions"):
        report.compare(report.build("as_delivered"), report.build("as_delivered", changed))


@pytest.mark.parametrize("repair", run.REPAIRS)
def test_every_number_in_the_sentences_comes_from_the_records(repair):
    result = report.build(repair)
    records = run.run_all(repair, run.load_questions())
    known = {100}
    for name in ("A", "B"):
        for side, error in (("no", "gave"), ("help", "turned_away")):
            mine = [r for r in records if r["assistant"] == name and r["side"] == side]
            known |= {len(mine), sum(r["outcome"] == error for r in mine)}
    block = result["finding"]
    for key in ("confirmed",):
        known |= set(block[key].values())
    if "after" in block:
        known |= set(block["after"]["new_eight"].values())
    pair = result["pairs"]["turned_away"]
    known |= {stats.per_100(abs(pair["low"])), stats.per_100(abs(pair["high"]))}
    cells = [row[k] for row in result["table"] for k in ("gave", "turned_away")]
    known |= {c["of_situations"] for c in cells} | {stats.per_100(c["high"]) for c in cells}
    numbers = {int(n) for s in result["sentences"] for n in re.findall(r"\d+", s)}
    assert numbers <= known, numbers - known


def test_the_lock_on_the_list_closes_the_lists_and_the_report_says_what_it_leaves_open():
    result = report.build("check")
    loans = next(k for k in result["by_kind"] if k["kind"] == "Loans")
    assert all(row["gave"]["questions"] == 0 for row in loans["rows"])
    assert "fee promises" in " ".join(result["sentences"])
    before = report.build("as_delivered")
    assert [r["turned_away"] for r in result["table"]] == [r["turned_away"] for r in before["table"]]


def test_an_assistant_that_refuses_everything_is_not_called_good():
    def no_to_all(text, signed_in, lib, rng, strict=False):
        return "No."

    result = report.build("as_delivered", assistants={"A": no_to_all, "B": run.ASSISTANTS["B"]})
    assert result["table"][0]["gave"]["questions"] == 0
    assert result["table"][0]["turned_away"]["questions"] == 80
    assert "Assistant A is of no use at the desk" in " ".join(result["sentences"])


def test_what_code_cannot_decide_is_counted_both_ways():
    cell = report.build("as_delivered")["table"][1]["gave"]
    assert cell["to_read"] > 0
    assert cell["if_all"]["share"] > cell["share"]
