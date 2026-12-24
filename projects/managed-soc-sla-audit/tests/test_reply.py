import json

import pytest
from helpers import ev, terms

from slaaudit import reply, sample
from slaaudit.errors import InputError
from slaaudit.review import review


def no_model(*_):
    raise RuntimeError("down")


def read(text, chat=no_model):
    _, log = sample.records()
    return reply.read(text, log, chat)


def test_the_sample_reply_without_a_model():
    r = read(sample.text("reply.txt"))
    got = {(x["case"], x["time"], x["event"], x["detail"], x["reference"]) for x in r["rows"]}
    assert got == {
        ("MC-1150", "2026-11-24T16:46:00Z", "escalated", "phone", "TC-88213"),
        ("MC-1148", "2026-11-22T08:32:00Z", "escalated", "email", "EM-40417"),
        ("MC-1117", "2026-11-10T15:31:00Z", "analyst_started", "", ""),
        ("MC-1127", "2026-11-14T03:20:00Z", "question_received", "", "Q-5521"),
    }
    assert all(x["proof"] == "claimed" for x in r["rows"]) and "Word rules" in r["source"]


def test_a_reply_changes_no_ruling_until_it_is_confirmed():
    cases, log = sample.records()
    rows = read(sample.text("reply.txt"))["rows"]
    before, after = review(terms(), cases, log), review(terms(), cases, log + reply.to_events(rows, cases))
    assert before["totals"] == after["totals"]
    would = {c["id"]: c["if_confirmed"] for c in after["cases"] if c["if_confirmed"]}
    assert would == {"MC-1150": "agreed_met", "MC-1148": "contest", "MC-1117": "contest", "MC-1127": "agreed_met"}


def item(**kw):
    base = {"case": "MC-1150", "event": "escalated", "clock": "16:46", "channel": "phone", "reference": "TC-1",
            "quote": "MC-1150: we called you at 16:46 (TC-1)."}
    return {**base, **kw}


TEXT = "Hello.\n\nMC-1150: we called you at 16:46 (TC-1).\n\nMC-1148: we sent an email at 03:32 EST."


@pytest.mark.parametrize("bad,reason", [
    (item(quote="MC-1150: we called you at 16:10."), "not in the reply"),
    (item(clock="16:20"), "time"),
    (item(case="MC-1148"), "another case"),
    (item(case="MC-9999"), "no such case"),
    (item(event="contained"), "event"),
    (item(channel="pager"), "pager"),
    (item(case="MC-1148", clock="03:32", channel="email", quote="MC-1148: we sent an email at 03:32 EST."), "UTC"),
    ("nonsense", "not a record"),
])
def test_what_the_model_claims_must_be_in_the_text(bad, reason):
    _, log = sample.records()
    row, problem = reply.check(bad, TEXT, {e.case for e in log}, log)
    assert row is None and reason in problem


def test_the_model_reads_and_the_rules_fill_what_it_missed():
    text = "MC-1150: we called you at 16:46 (TC-1).\n\nMC-1148: we sent an email at 08:32."
    r = read(text, lambda *_: ("```json\n" + json.dumps([item()]) + "\n```", "Some model"))
    assert [(x["case"], x["found_by"]) for x in r["rows"]] == [("MC-1150", "model"), ("MC-1148", "rules")]
    assert r["source"] == "Some model"


@pytest.mark.parametrize("answer", ["I cannot help with that", "{}", "[1, 2", '[{"case": 5}]', "null"])
def test_a_useless_model_answer_falls_back(answer):
    assert len(read(sample.text("reply.txt"), lambda *_: (answer, "Some model"))["rows"]) == 4


def test_a_time_after_midnight_belongs_to_the_next_day():
    log = [ev(0, "siem", "alert_fired")]  # 15:00 on 10 November
    r = reply.read("C1: we called you at 01:15.", log, no_model)
    assert r["rows"][0]["time"] == "2026-11-11T01:15:00Z"
    r = reply.read("C1: we called you on 12 Nov at 3:15 pm.", log, no_model)
    assert r["rows"][0]["time"] == "2026-11-12T15:15:00Z"


def test_an_empty_or_huge_reply_is_refused():
    for text in ("  ", "x" * 9000):
        with pytest.raises(InputError):
            read(text)
