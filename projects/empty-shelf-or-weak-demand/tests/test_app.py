"""The page's own promises, through real requests."""

import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from shelfdrop import method
from shelfdrop.main import app, desk

client = TestClient(app)


def page(choice="clean"):
    return client.get("/api/explain", params={"normal": choice}).json()


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Explain the drop" in client.get("/").text


def test_the_choice_moves_the_steps_the_sentence_and_the_score():
    clean, last = page("clean"), page("lastyear")
    assert clean["steps"] != last["steps"] and clean["sentence"] != last["sentence"]
    assert clean["totals"] != last["totals"]


@pytest.mark.parametrize("choice", list(method.CHOICES))
def test_steps_sum_and_actions_are_tied_to_a_step(choice):
    data = page(choice)
    assert data["before"] + sum(s["usd"] for s in data["steps"]) == pytest.approx(data["after"], abs=0.005)
    assert 1 <= len(data["actions"]) <= 3
    keys = {s["key"] for s in data["steps"]}
    assert all(a["step"] in keys for a in data["actions"])
    assert data["actions"] == sorted(data["actions"], key=lambda a: a["usd"])
    assert "null" not in data["sentence"] and "None" not in data["sentence"]


@pytest.mark.parametrize("choice", list(method.CHOICES))
def test_sixty_cases_are_counted_apart_for_each_choice(choice):
    totals = page(choice)["totals"]
    assert totals["cases"] == 60 == totals["right"] + totals["wrong"] + totals["cannot"]
    assert totals["shelf_cases"] == 18 and totals["shelf_called_demand"] == 0


def test_every_step_opens_a_rule_with_its_sql():
    rules = client.get("/api/start").json()["rules"]
    for step in page()["steps"]:
        assert step["rules"] and all(rules[r]["sql"] and rules[r]["says"] for r in step["rules"])


def test_csv_has_the_steps_and_their_rules():
    rows = list(csv.DictReader(io.StringIO(client.get("/api/steps.csv?normal=clean").text)))
    assert [r["step"] for r in rows][1:-1] == list(method.STEPS.values())
    assert all(r["rules_in_words"] for r in rows)


def test_an_unknown_choice_is_refused():
    for url in ("/api/explain?normal=best", "/api/steps.csv?normal='; DROP TABLE day"):
        assert client.get(url).status_code == 422


def test_nothing_a_visitor_sends_changes_what_the_next_one_sees():
    before = json.dumps(desk.choices, sort_keys=True)
    page("eight")
    assert client.post("/api/explain").status_code == 405
    assert json.dumps(desk.choices, sort_keys=True) == before
