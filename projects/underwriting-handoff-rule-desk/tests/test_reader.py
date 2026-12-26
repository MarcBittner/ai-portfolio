import json
import re
from pathlib import Path

import pytest

from handoffdesk import reader

TEXT = """Application, 2026-12-10
Operations: custom kitchen cabinets
Roof replaced in 2014
Building is fully sprinklered

Broker email
With the second building the values now total $27.5 million.

Schedule of values 2026-12-08:
Total insured value: $19,500,000

Loss run, 2026-11-30
Total incurred, five years: $42,300

Inspection report
Sprinklers in the front office only.
Hazard lookup
35 miles from the coast
"""
YEAR = 2026


def found(readings, docs):
    return {(docs[r["doc"]]["title"], r["fact"]): r["value"] for r in readings}


def test_rules_read_each_fact_from_its_own_document():
    docs = reader.split(TEXT)
    assert [(d["title"], d["date"], d["from"]) for d in docs[:3]] == [
        ("Application", "2026-12-10", "broker"), ("Broker email", None, "broker"), ("Schedule of values", "2026-12-08", "broker")]
    assert found(reader.by_rules(docs, YEAR), docs) == {
        ("Application", "ops"): "Cabinet making", ("Application", "roof"): 12, ("Application", "sprinklers"): "yes",
        ("Broker email", "tiv"): 27_500_000, ("Schedule of values", "tiv"): 19_500_000, ("Loss run", "losses"): 42_300,
        ("Inspection report", "sprinklers"): "no", ("Hazard lookup", "coast"): 35}


@pytest.mark.parametrize("line,fact,value", [
    ("No losses in the last five years", "losses", 0),
    ("Losses: none", "losses", 0),
    ("Incurred losses of $310k", "losses", 310_000),
    ("Total incurred, last five years: $1,250,000", "losses", 1_250_000),
    ("TIV $4.2M", "tiv", 4_200_000),
    ("The roof is 23 years old", "roof", 23),
    ("Roof: 1 year old", "roof", 1),
    ("New roof fitted 2026", "roof", 0),
    ("Not sprinklered", "sprinklers", "no"),
    ("Sprinklers: none", "sprinklers", "no"),
    ("0.5 miles to the shore", "coast", 0.5),
    ("They sell roofing shingles; roofing supplies store", "ops", "Building supply"),
])
def test_rules_on_single_lines(line, fact, value):
    docs = reader.split(line)
    assert [r["value"] for r in reader.by_rules(docs, YEAR) if r["fact"] == fact] == [value]


@pytest.mark.parametrize("line", ["Call us on 555 0100", "Roof is in good order", "Sprinkler quote to follow", "Premium last year $12,000",
                                  "TIV $" + "9" * 5000, "Roof " + "9" * 5000 + " years old", "9" * 400 + " miles from the coast"])
def test_rules_do_not_guess(line):
    assert reader.by_rules(reader.split(line), YEAR) == []


def test_a_date_that_does_not_exist_counts_as_no_date():
    assert reader.split("Loss run, 2026-13-45\nNo losses")[0]["date"] is None


def item(document, fact, value, quote):
    return {"document": document, "fact": fact, "value": value, "quote": quote}


@pytest.mark.parametrize("bad,why", [
    (item("Loss run", "losses", 42300, "Total incurred is $42,300"), "not in"),
    (item("Schedule of values", "tiv", 1_950_000, "Total insured value: $19,500,000"), "does not contain"),
    (item("Website", "ops", "Office", "offices"), "no document"),
    (item("Application", "ops", "Bank robbing", "Operations: custom kitchen cabinets"), "not a class"),
    (item("Application", "sprinklers", "yes", "Operations: custom kitchen cabinets"), "sprinkler"),
    (item("Application", "premium", 5, "Roof replaced in 2014"), "not one of the six"),
    (item("Application", "roof", 30, "Roof replaced in 2014"), "does not contain"),
    (item("Schedule of values", "tiv", 19_500, "Total insured value: $19,500"), "cut short"),
    (item("Application", "roof", 2, "Roof replaced in 2"), "cut short"),
    (item("Loss run", "losses", True, "Total incurred, five years: $42,300"), "not a number"),
])
def test_a_model_reading_the_text_does_not_back_is_dropped(bad, why):
    kept, dropped = reader.check([bad], reader.split(TEXT), YEAR)
    assert kept == [] and why in dropped[0]["why"]


def test_a_model_cannot_hide_a_disagreement_the_rules_saw():
    docs = reader.split(TEXT)
    only_one = json.dumps({"readings": [item("Schedule of values", "tiv", 19_500_000, "Total insured value: $19,500,000")]})
    out = reader.read(TEXT, YEAR, chat=lambda *_: (only_one, "test model"))
    assert out["reader"]["kind"] == "model" and out["reader"]["label"] == "test model"
    assert sorted(r["value"] for r in out["readings"] if r["fact"] == "tiv") == [19_500_000, 27_500_000]
    assert {r["by"] for r in out["readings"] if r["fact"] == "tiv"} == {"model and rules", "rules"}
    assert out["docs"] == docs


@pytest.mark.parametrize("reply", ["sorry", "[]", '{"readings": 5}', '{"readings": ["x", null]}', "null"])
def test_a_useless_reply_falls_back_to_the_rules(reply):
    out = reader.read(TEXT, YEAR, chat=lambda *_: (reply, "m"))
    assert out["reader"]["kind"] == "rules" and len(out["readings"]) == 8 and out["reader"]["note"]


def test_a_dead_gateway_falls_back_to_the_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    out = reader.read(TEXT, YEAR)
    assert out["reader"]["kind"] == "rules" and "did not answer" in out["reader"]["note"]


def test_no_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model is connected" in reader.read(TEXT, YEAR)["reader"]["note"]


def test_the_page_and_the_reader_know_the_same_classes():
    page = (Path(__file__).parents[1] / "web/src/guidelines.ts").read_text()
    assert re.findall(r'^  cls\("([^"]+)"', page, re.MULTILINE) == list(reader.CLASSES)
