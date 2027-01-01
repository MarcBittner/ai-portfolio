"""What a model says is checked; without a model, or when it fails, plain rules read the sentence."""

import json

from summarycheck import read
from summarycheck.reports import DEMO, EVAL, trial

GOOD = [{"finding": "effusion", "organ": "pleura", "side": "right", "status": "present", "sizes": [],
         "quote": "right pleural effusion"}]
SENTENCE = "Moderate right pleural effusion."


def answer(items):
    return lambda sentence: json.dumps({"items": items})


def test_a_checked_live_answer_is_used(monkeypatch):
    monkeypatch.setattr(read, "ask_model", answer(GOOD))
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid/v1")
    assert read.read_sentence(SENTENCE, {}) == (GOOD, "live")


def test_an_invented_quote_side_or_size_is_refused(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid/v1")
    for bad in ({"quote": "left pleural effusion"}, {"side": "left"},
                {"sizes": [{"value": 9, "unit": "mm", "when": "now"}]}, {"finding": "unicorn"}):
        monkeypatch.setattr(read, "ask_model", answer([{**GOOD[0], **bad}]))
        items, source = read.read_sentence(SENTENCE, {})
        assert source == "rules" and items[0]["side"] == "right"


def test_a_dead_gateway_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1/v1")
    assert read.read_sentence(SENTENCE, {})[1] == "rules"


def test_rules_read_negation_side_uncertainty_and_size():
    item = read.rules_read("No fracture on the left.")[0]
    assert (item["finding"], item["side"], item["status"]) == ("fracture", "left", "absent")
    item = read.rules_read("A small bleed inside the skull on the left cannot be excluded.")[0]
    assert (item["finding"], item["status"]) == ("haemorrhage", "uncertain")
    item = read.rules_read("Right thyroid nodule measuring 0.9 cm, previously 6 mm.")[0]
    assert [(s["value"], s["when"]) for s in item["sizes"]] == [(0.9, "now"), (6, "before")]


def test_every_recorded_reading_passes_the_code_check():
    for report in DEMO + EVAL:
        for sentence in report.findings + report.summary:
            assert read.validate(report.readings[sentence], sentence) is not None, (report.id, sentence)


def test_eighty_labelled_reports():
    counts = trial("recorded")
    assert (counts["faulty"], counts["clean"]) == (40, 40)
    assert counts["missed"] == [] and counts["false_alarms"] == []


def test_the_demo_reports_show_their_planted_fault_and_nothing_else():
    counts = trial("recorded", DEMO)
    assert counts["missed"] == [] and counts["false_alarms"] == []


def test_a_short_or_misspelt_side_is_still_read():
    for word, side in (("lt", "left"), ("lfet", "left"), ("Rt.", "right"), ("rigth", "right")):
        assert read.rules_read(f"Small {word} pleural effusion.")[0]["side"] == side


def test_a_live_answer_that_drops_the_named_side_is_refused(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid/v1")
    monkeypatch.setattr(read, "ask_model", answer([{**GOOD[0], "side": "none"}]))
    assert read.read_sentence(SENTENCE, {})[1] == "rules"
