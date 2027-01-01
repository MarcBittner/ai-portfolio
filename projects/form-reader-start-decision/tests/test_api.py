import csv
import io
import json
import re

import pytest
from fastapi.testclient import TestClient

from formstart.api import app

client = TestClient(app)


def check(done="nothing"):
    return client.get("/api/check", params={"done": done}).json()


def money(result):
    return int(re.search(r"\$([\d,]+)", result["money"]).group(1).replace(",", ""))


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "May we start the AI form reader" in client.get("/").text


def test_three_of_four_and_the_step_that_grew():
    result = check()
    assert result["sentence"].startswith("Start Monday for three of four groups. Hold the free-medicine group")
    assert "first shipment later" in result["sentence"]
    grown = [s["name"] for s in result["steps"]["steps"] if s["grown"]]
    assert grown == ["Approved or aid granted"]
    assert any("Approved or aid granted" in p["text"] for p in result["points"])


def test_training_adds_money_but_does_not_free_the_held_group():
    before, after = check(), check("training")
    assert money(after) > money(before)
    assert [r["kind"] for r in after["rows"]] == [r["kind"] for r in before["rows"]]


def test_income_check_says_how_many_cases_are_missing():
    result = check("income")
    assert result["rows"][3]["kind"] == "tell"
    assert re.search(r"[\d,]+ more\. At about \d+ a week", result["more"])
    assert "2027" not in result["more"]


@pytest.mark.parametrize("done", ["nothing", "training", "income"])
def test_no_empty_values_in_what_is_shown(done):
    text = json.dumps(check(done))
    assert not re.search(r"\b(None|null|undefined|NaN)\b", text)


def test_csv_opens_as_a_table():
    body = client.get("/api/groups.csv").content
    assert body.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(body.decode("utf-8-sig"))))
    assert len(rows) == 6
    assert {len(r) for r in rows} == {12}


def test_unknown_choice_is_refused():
    assert client.get("/api/check", params={"done": "all"}).status_code == 422


def test_the_cause_is_said_only_while_the_income_page_is_missed():
    assert "income page missing" in check()["steps"]["text"]
    assert "income page missing" not in check("income")["steps"]["text"]
