import datetime as dt

import jsonschema
import polars as pl
import pytest

from oneanswer import contract, metric
from oneanswer.contract import Signs

FIRM = "bluefinch"


def count(lake, load="arrived", group_by="none", **signs):
    return metric.count(lake, load, FIRM, contract.for_signs(Signs(**signs)), group_by)


def test_a_person_is_counted_once_and_the_raw_tables_say_otherwise(lake):
    answer = count(lake)
    rows, _ = lake.curated(FIRM, "arrived")
    assert rows["staff_no"].n_unique() == rows.height
    raw = metric.raw_counts(lake, "arrived", FIRM, contract.for_signs(Signs()))
    assert raw["learning_system_rows"] > answer["value"] > raw["personnel_system_ticks"]
    assert raw["people_with_two_accounts"] >= 1
    assert raw["people_at_two_clinics"] >= 1


def test_local_dates_decide_the_year_not_utc(lake):
    people, _ = lake.curated(FIRM, "arrived")
    new_year_utc = lake.raw("arrived", "lms_attempts").filter(
        (pl.col("client_id") == FIRM) & (pl.col("tested_at").dt.date() == dt.date(2026, 1, 1)) &
        (pl.col("test_score") >= 80))
    assert new_year_utc.height
    only_then = people.filter(pl.col("staff_no").is_in(new_year_utc["staff_no"].to_list()))
    assert dt.date(2025, 12, 31) in only_then["passed_on"].to_list()


def test_the_definition_moves_the_figure(lake):
    values = {(f, w): count(lake, finished=f, window=w)["value"]
              for f in ("passed_test", "opened_last_page") for w in ("calendar_year", "days_365")}
    assert len(set(values.values())) == 4
    assert values["opened_last_page", "calendar_year"] > values["passed_test", "calendar_year"]
    assert values["passed_test", "days_365"] > values["passed_test", "calendar_year"]


def test_without_the_sign_there_is_no_number(lake):
    answer = count(lake, sign=False)
    assert not answer["allowed"] and answer["reason"] == "no_definition" and "value" not in answer


def test_the_contract_is_checked_against_the_standard_schema():
    signed = contract.for_signs(Signs())
    contract.validate(signed)
    signed["schema"][0]["made_up_key"] = 1
    with pytest.raises(jsonschema.ValidationError):
        contract.validate(signed)


@pytest.mark.parametrize("load,word", [("renamed", "last_page_at"), ("empty_ids", "staff_no")])
def test_a_load_that_breaks_the_contract_never_reaches_the_curated_table(lake, load, word):
    state = lake.state(load)
    assert state.held and any(word in r for r in state.reasons)
    assert state.curated_version == 0 and state.age_hours > 24
    good = lake.state("arrived")
    assert good.curated_version == 1 and good.age_hours < 24 and not good.held


def test_a_held_load_gives_yesterdays_number_and_says_so(lake):
    held, fresh = count(lake, load="renamed"), count(lake)
    assert held["value"] < fresh["value"]
    assert held["load"]["held"] and held["load"]["age_hours"] > 24
    assert "yesterday" in held["message"]


def test_the_curated_table_can_be_read_as_before_the_last_load(lake):
    assert count(lake)["before_last_load"] == count(lake, load="renamed")["value"]


def test_small_groups_are_not_given_and_cannot_be_subtracted(lake):
    answer = count(lake, group_by="clinic")
    hidden = [g for g in answer["groups"] if g["finished"] is None]
    assert {g["clinic"] for g in hidden} >= {"Harbour"}
    assert len(hidden) >= 2
    assert all(g["of"] is None for g in hidden)


def test_the_other_firms_files_are_never_opened(lake):
    rows, files = lake.curated("quillon", "arrived")
    assert files and all("client_id=quillon" in f for f in files)
    assert set(rows["client_id"]) == {"quillon"}
    assert lake.curated("nobody", "arrived")[0].height == 0
