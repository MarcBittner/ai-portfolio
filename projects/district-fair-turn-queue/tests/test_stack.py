"""The running system: one rush under each setting."""

import json

import pytest


@pytest.fixture(scope="module")
def runs(stack):
    return {setting: stack.run(setting) for setting in ("fair", "one_line")}


@pytest.mark.parametrize("setting", ["fair", "one_line"])
def test_every_application_is_there_exactly_once(runs, setting):
    counts = runs[setting][1]["counts"]
    assert counts["sent"] == counts["stored"] == counts["confirmed"] > 200
    assert counts["lost"] == counts["double"] == 0
    assert counts["sent_twice"] > 0


@pytest.mark.parametrize("setting", ["fair", "one_line"])
def test_the_big_district_is_told_busy_and_tries_again(runs, setting):
    result = runs[setting][1]
    assert result["counts"]["busy_replies"] > 0
    assert result["counts"]["busy_replies_other_districts"] == 0
    assert result["busy_sample"] == {"status": 429, "retry_after": "1",
                                     "message": "Busy, your place is kept, trying again"}


@pytest.mark.parametrize("setting", ["fair", "one_line"])
def test_eight_ways_in_are_refused_and_each_gets_through_without_protection(runs, setting):
    ways = runs[setting][1]["ways"]
    assert len(ways) == 8
    for way in ways:
        assert way["refused"] is True, way
        assert way["open_copy_got_through"] is True, way


def test_a_third_worker_starts_for_the_backlog_and_stops(runs):
    for setting in ("fair", "one_line"):
        scale = runs[setting][1]["third_worker"]
        assert 0 < scale["asked_at"] < scale["working_at"] < scale["stopped_at"]


def test_both_settings_send_the_same_rush(runs):
    assert runs["fair"][1]["rush"] == runs["one_line"][1]["rush"]


def test_no_internal_id_or_empty_value_in_the_result(runs):
    text = json.dumps(runs["fair"][1]["ways"])
    assert "null" not in text and "None" not in text and "undefined" not in text


def test_only_a_fair_turn_keeps_the_other_districts_within_the_limit(runs):
    fair, one_line = runs["fair"][1], runs["one_line"][1]
    assert fair["others_longest_wait"] <= fair["limit"] < one_line["others_longest_wait"]
