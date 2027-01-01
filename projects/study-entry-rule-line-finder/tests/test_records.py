"""The 60 labelled records, and the reader's check on what the model says."""
from linefinder import study
from linefinder.reader import check, key, read_notes
from linefinder.study import LABELS, RECORDS, evaluate


def test_nobody_is_wrongly_let_in_on_the_labelled_records():
    score = evaluate()["score"]
    assert len(RECORDS) == len(LABELS) == 60
    assert score["wrongly_in"] == []
    assert score["right"] + len(score["wrongly_out"]) + len(score["needless_nurse"]) == 60


def test_changing_a_rule_names_who_moved_and_by_which_line():
    moved = evaluate({"hba1c_days": 180})["moved"]
    assert moved
    assert all(m["from"] != m["to"] and m["because"] for m in moved)
    assert evaluate()["moved"] == []


def test_every_recorded_note_passes_the_quote_check():
    readings, source = read_notes(RECORDS)
    assert source == "recorded"
    assert all(f["says"] == g["says"] for k, facts in readings.items() for f, g in zip(facts, check_all(k, facts)))


def check_all(k, facts):
    text = next(x["text"] for r in RECORDS for x in r["lines"] if x["kind"] == "Note" and key(x["date"], x["text"]) == k)
    return [check(f, text) for f in facts]


def test_a_quote_the_note_does_not_contain_becomes_unsure_not_silence():
    fact = {"topic": "glp1", "says": "never", "quote": "never used it", "when": None}
    assert check(fact, "Takes Ozempic weekly.") == {**fact, "says": "unsure", "quote": "Takes Ozempic weekly."}
    assert check({"topic": "shoes", "says": "x", "quote": "a"}, "a") is None


def test_a_live_model_that_fails_falls_back_to_the_recorded_answers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")

    def broken(prompt):
        raise OSError("down")

    readings, source = read_notes(RECORDS, ask=broken)
    assert source == "recorded_after_failure"
    assert readings == read_notes(RECORDS, ask=None)[0]


def test_a_visitor_never_waits_for_a_live_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    study.notes.cache_clear()
    source = study.notes()[1]
    study.notes.cache_clear()
    assert source == "recorded"
