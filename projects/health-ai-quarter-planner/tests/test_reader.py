import json
from datetime import date

import pytest

from aiquarter.reader import read, read_rules

TEXT = """1. Permitted use. The data may be used only for external quality review and program evaluation, and not for research.
2. Models. The Contractor shall not use the data to train any machine learning model.
3. Subcontractors. Disclosure to a subcontractor or hosted service requires prior written approval of the Department.
4. Location. Data must not be stored, accessed or processed outside the United States.
5. Linkage. The data may be linked with other sources held by the Contractor.
6. Decisions. No adverse decision may be made without review by a qualified clinician.
7. Reporting. No table may show a cell based on fewer than 20 people.
8. Term. This agreement expires on June 30, 2027. Requests for approval are answered within 45 calendar days."""


def test_reads_each_clause_with_its_words():
    t, quotes = read_rules(TEXT)
    assert t.purposes == ["external_quality_review", "program_evaluation"]
    assert (t.train, t.outside, t.abroad, t.link) == ("no", "ask", "no", "yes")
    assert (t.human_review, t.smallest_cell, t.ends, t.notice_days) == (True, 20, date(2027, 6, 30), 45)
    assert all(q in TEXT for q in quotes.values()) and quotes["train"].startswith("The Contractor shall not")


@pytest.mark.parametrize("text,key,value", [
    ("The data shall be used for no purpose other than quality improvement.", "purposes", ["quality_improvement"]),
    ("The data shall not be used for any purpose except utilization review.", "purposes", ["utilization_review"]),
    ("Data may be used for quality improvement but not for payment integrity.", "purposes", ["quality_improvement"]),
    ("Models may be trained on the data; outside vendors may not receive it.", "train", "yes"),
    ("Models may be trained on the data; outside vendors may not receive it.", "outside", "no"),
    ("The data may not be linked with other files without prior written approval.", "link", "ask"),
    ("No approval will be given to link the data with other files.", "link", "no"),
    ("Data must remain within the United States.", "abroad", "no"),
    ("Counts of 10 or fewer must be suppressed.", "smallest_cell", 11),
    ("The minimum cell size is 11.", "smallest_cell", 11),
    ("Agreement ends 2028-02-29.", "ends", date(2028, 2, 29)),
    ("Agreement ends 2/31/2028.", "ends", None),
    ("Amendment requests need 20 business days.", "notice_days", 28),
    ("The data may be disclosed to subcontractors who sign this agreement.", "outside", "ask"),
    ("Data may be shared with third parties provided they accept these terms.", "outside", "ask"),
    ("The data may be used for research with approval of the review board.", "purposes", None),
    ("The parties like tea.", "train", "silent"),
    ("", "purposes", None),
])
def test_wordings(text, key, value):
    assert getattr(read_rules(text)[0], key) == value


def test_two_clauses_on_one_topic_give_the_stricter_answer():
    t, _ = read_rules("Models may be trained on the data. Training a model needs prior written approval.")
    assert t.train == "ask"


def answer(**terms):
    return lambda system, text: (json.dumps({"terms": terms}), "test model")


def test_a_yes_from_the_model_alone_is_shown_but_does_not_allow_anything():
    text = "Custodian consents to algorithms learning from the files. Statistical work on quality is welcome."
    assert read_rules(text)[0].train == "silent"
    r = read(text, answer(train={"value": "yes", "quote": "consents to algorithms learning from the files"},
                          purposes={"value": ["quality_improvement"], "quote": "Statistical work on quality is welcome"}))
    assert r["terms"]["train"] == "silent" and r["terms"]["purposes"] is None and r["used_model"]
    assert r["model_says"] == {"train": "yes", "purposes": ["quality_improvement"]} and r["confirm"] == ["train", "purposes"]
    assert r["quotes"]["train"].startswith("consents to algorithms")


def test_a_limit_only_the_model_sees_is_kept():
    text = "Custodian objects to algorithms learning from the files."
    r = read(text, answer(train={"value": "no", "quote": "objects to algorithms learning from the files"}))
    assert r["terms"]["train"] == "no" and r["confirm"] == ["train"]


def test_invented_quote_is_thrown_away():
    r = read(TEXT, answer(train={"value": "yes", "quote": "The Contractor may train any model it likes"}))
    assert r["terms"]["train"] == "no"
    assert any("not in the text" in x for x in r["rejected"])


def test_a_softer_model_answer_never_wins():
    q = "The Contractor shall not use the data to train any machine learning model"
    r = read(TEXT, answer(train={"value": "yes", "quote": q}))
    assert r["terms"]["train"] == "no" and "train" in r["confirm"]


def test_a_stricter_model_answer_wins_and_is_flagged():
    q = "The data may be linked with other sources held by the Contractor"
    r = read(TEXT, answer(link={"value": "ask", "quote": q}, smallest_cell={"value": 50, "quote": "fewer than 20 people"}))
    assert r["terms"]["link"] == "ask" and "link" in r["confirm"]
    assert r["terms"]["smallest_cell"] == 20


@pytest.mark.parametrize("reply", ["not json", "[]", '{"terms": 3}', '{"terms": {"train": {"value": 7, "quote": null}}}'])
def test_nonsense_from_the_model_leaves_the_rules_answer(reply):
    r = read(TEXT, lambda s, t: (reply, "test model"))
    assert r["terms"]["train"] == "no" and r["terms"]["outside"] == "ask"


def test_model_gone():
    def down(system, text):
        raise OSError("connection refused")
    r = read(TEXT, down)
    assert not r["used_model"] and r["source"].startswith("Plain rules") and r["terms"]["train"] == "no"


def test_no_gateway_means_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert not read(TEXT)["used_model"]
