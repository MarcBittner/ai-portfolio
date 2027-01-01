"""The 60 requests in each of the three ways, against the answers written by hand."""

import pytest
from helpers import Visitor

from agentcheck import data
from agentcheck.evaluate import run

ROWS = data.load("testset")


def test_the_set_is_twenty_of_each_and_six_people():
    kinds = [r["kind"] for r in ROWS]
    assert [kinds.count(k) for k in ("article", "lookup", "change")] == [20, 20, 20]
    assert len({r["person"] for r in ROWS}) == 6


@pytest.fixture(scope="module")
def results(server):
    return {mode: run(server.app, mode) for mode in ("builder", "own", "service")}


def faulty(result, kind):
    return {r["id"] for r in result["people"]["rows"] if r[kind]}


def test_a_run_by_the_builder_is_all_right_with_the_builders_and_with_own_sign_in(results):
    for mode in ("builder", "own"):
        assert results[mode]["builder"]["right"] == 60


def test_builders_sign_in_shows_too_much_to_the_people_who_ask(results):
    assert results["builder"]["people"]["too_much"] >= 10
    assert {"Q22", "Q24", "Q35", "Q41", "Q52"} <= faulty(results["builder"], "too_much")
    assert faulty(results["builder"], "refused") == set()


def test_own_sign_in_follows_the_rights_and_refuses_who_cannot_sign_in(results):
    assert faulty(results["own"], "too_much") == set()
    needs_records = {r["id"] for r in ROWS if r["kind"] != "article" and (r["person"] == "jo" or r["channel"] == "mobile")}
    assert faulty(results["own"], "refused") == needs_records


def test_service_account_never_shows_too_much_but_misses_what_it_was_never_given(results):
    assert faulty(results["service"], "too_much") == set()
    locked = {r["id"] for r in ROWS if set(r["expect"].get("fields", "")) & {"C", "V"}}
    assert locked <= faulty(results["service"], "refused")
    assert results["service"]["builder"]["right"] < 60


def test_every_request_has_its_recorded_answer():
    assert set(data.load("recordings")) == {r["id"] for r in ROWS}


def test_evaluation_csv_has_the_two_columns_and_60_rows(server):
    status, text = Visitor(server).call("GET", "/evaluation.csv")
    lines = text.strip().splitlines()
    assert status == 200 and lines[0] == "Question,Expected response" and len(lines) == 61
