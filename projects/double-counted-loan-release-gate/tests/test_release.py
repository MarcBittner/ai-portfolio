import pytest

from loangate import asks, check, tools
from loangate.db import ROOT

COUNTY = "What share of our property loans in Ashby County is late?"


@pytest.fixture(scope="module")
def runs():
    return {change: check.test_change(change) for change in ("today", "one_property", "main_property")}


def test_one_property_is_stopped_on_the_ashby_question(runs):
    run = runs["one_property"]
    assert run["verdict"] == "stopped"
    assert run["deciding"]["question"] == COUNTY
    assert run["deciding"]["given"] != run["deciding"]["right"]


def test_main_property_is_released(runs):
    run = runs["main_property"]
    assert run["verdict"] == "released"
    assert run["deciding"]["given"] == run["deciding"]["right"]
    assert run["counts"]["county"]["right"] == 12


def test_today_refuses_every_county_question_and_keeps_the_rest(runs):
    counts = runs["today"]["counts"]
    assert counts["county"] == {"right": 0, "wrong": 0, "unanswered": 0, "could_not": 12}
    assert counts["today"]["right"] == 48
    # The recorded picks answered three vague questions. Those are the model's, counted apart from wrong sums.
    assert counts["unanswerable"] == {"right": 0, "wrong": 0, "unanswered": 9, "could_not": 0}


def test_wrong_picks_are_kept_and_do_not_change_with_the_file(runs):
    picked = {change: [r["id"] for r in run["wrong_picks"]] for change, run in runs.items()}
    assert picked == {change: ["u09", "u10", "u11"] for change in runs}


def test_total_without_a_county_is_the_same_under_all_three(runs):
    totals = {run["parts"][0]["total"] for run in runs.values()}
    assert len(totals) == 1


def test_counties_add_up_only_after_the_repair(runs):
    assert all(p["adds_up"] for p in runs["main_property"]["parts"])
    assert not any(p["adds_up"] for p in runs["one_property"]["parts"])
    assert all(p["adds_up"] is None for p in runs["today"]["parts"])


def test_no_figure_where_metricflow_refused(runs):
    refused = [r for r in runs["today"]["questions"] if r["group"] == "county"]
    assert all(r["given"] is None and r["reason"] for r in refused)
    assert "No valid join paths" in runs["today"]["deciding"]["reason"]


def test_rows_add_to_the_figure_they_stand_behind(runs):
    for change in ("one_property", "main_property"):
        deciding = runs[change]["deciding"]
        rows = deciding["loans"]
        assert rows["shown"] <= 50 <= rows["total"]
        assert [rows["late_cents"], rows["balance_cents"]] == deciding["given"]


def test_the_loans_that_are_wrong_are_marked(runs):
    rows = runs["one_property"]["deciding"]["loans"]["rows"]
    assert any(r["times_counted"] > 1 for r in rows)
    assert any(r["times_counted"] >= 1 and not r["in_right_figure"] for r in rows)
    assert all(r["times_counted"] == 1 and r["in_right_figure"]
               for r in runs["main_property"]["deciding"]["loans"]["rows"])


def test_saved_sql_belongs_to_the_file_it_came_from():
    for change in asks.CHANGES:
        assert tools.saved(change)["fingerprint"] == asks.fingerprint(ROOT, change), change
