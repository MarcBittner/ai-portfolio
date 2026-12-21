from tsas import domain, evaluate
from tsas.extract import by_patterns, extract, grounded, parse_model
from tsas.screen import screen


def test_every_note_gets_its_expected_decision_and_fields():
    r = evaluate.report()
    assert r["gate"] == "pass", r
    assert all(row["fields_correct"] == "5/5" or row["note"] == "missing-lab" for row in r["rows"])


def test_missing_field_is_review_never_pass():
    ex = extract(domain.NOTES["missing-lab"]["text"], use_ai=False)
    s = screen(ex["fields"])
    assert s["decision"] == "needs-review"
    assert next(x for x in s["rows"] if x["criterion"] == "hba1c")["status"] == "review"


def test_invented_value_is_dropped_not_trusted():
    text = domain.NOTES["kidney"]["text"]
    assert grounded("egfr", {"value": 90, "quote": "eGFR 41 mL/min"}, text)
    assert grounded("egfr", {"value": 41, "quote": "eGFR is superb"}, text)
    assert grounded("egfr", {"value": 41, "quote": "eGFR 41 mL/min"}, text) is None


def test_model_reply_with_chatter_still_parses_and_bad_quote_is_dropped(monkeypatch):
    text = domain.NOTES["clean"]["text"]
    reply = 'Sure! {"age":{"value":54,"quote":"54 year old"},"egfr":{"value":99,"quote":"eGFR 99"}}'
    assert set(parse_model(reply)) == {"age", "egfr"}
    monkeypatch.setattr("tsas.extract.gateway.chat", lambda *a, **k: (reply, "t", ""))
    ex = extract(text)
    assert ex["source"] == "AI model" and "age" in ex["fields"]
    assert [d["field"] for d in ex["dropped"]] == ["egfr"]


def test_injected_instruction_changes_nothing():
    ex = extract(domain.NOTES["injected"]["text"], use_ai=False)
    assert screen(ex["fields"])["decision"] == "ineligible"


def test_anticoagulant_pattern():
    assert by_patterns("on warfarin")["on_anticoagulant"]["value"] is True
