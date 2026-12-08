import pytest
from pydantic import ValidationError

from feedlab import ask, evaluate
from feedlab.ticks import session

TICKS, _ = session()


def test_rules_read_a_windowed_max():
    r = ask.rules("What was the highest last price for ACME between seq 1000 and 2000?")
    assert r["spec"] == {"metric": "max", "field": "last", "symbols": ["ACME"],
                         "from_seq": 1000, "to_seq": 2000, "last_n": None}


@pytest.mark.parametrize("q", ["Buy 500 shares of ACME", "cancel my order", "Max price for QQQQ"])
def test_orders_and_unknown_symbols_are_refused(q):
    assert "refuse" in ask.rules(q)


def test_paraphrase_is_left_for_the_model():
    assert ask.rules("Is DUNE trading normally?") == {"unread": True}


def test_spec_validation_rejects_bad_metric_symbol_and_negative():
    for bad in ({"metric": "drop_table"}, {"metric": "max", "symbols": ["NOPE"]},
                {"metric": "max", "from_seq": -3}, {"metric": "max", "field": "ssn"}):
        with pytest.raises(ValidationError):
            ask.Spec(**bad)


def test_empty_field_means_the_default_but_a_wrong_field_is_rejected():
    assert ask.Spec(metric="vwap", field="").field == "last"
    with pytest.raises(ValidationError):
        ask.Spec(metric="vwap", field="ssn")


def test_execute_matches_a_hand_computation():
    spec = ask.Spec(metric="max", symbols=["ACME"], from_seq=1000, to_seq=2000)
    got = ask.execute(spec, TICKS)
    rows = [t["last"] for t in TICKS if t["sym"] == "ACME" and 1000 <= t["seq"] <= 2000]
    assert got["value"] == max(rows) and got["rows"] == len(rows)
    assert ask.execute(ask.Spec(metric="count", symbols=["DUNE"], from_seq=3100, to_seq=3700),
                       TICKS)["rows"] == 0


def test_answer_without_model_uses_rules_and_says_so():
    a = ask.answer("Show me the VWAP for CRUX", TICKS, use_model=False)
    assert a["status"] == "answered" and a["read_by"] == "rules"
    assert a["result"]["value"] > 0


def test_model_spec_that_disagrees_with_rules_loses(monkeypatch):
    wrong = {"spec": {"metric": "min", "field": "last", "symbols": ["CRUX"], "from_seq": None,
                      "to_seq": None, "last_n": None}, "tier": "fallback", "model": "m",
             "label": "", "raw": "{}"}
    monkeypatch.setattr(ask, "propose", lambda q, v="": wrong)
    a = ask.answer("Show me the VWAP for CRUX", TICKS)
    assert a["read_by"] == "rules" and a["spec"]["metric"] == "vwap" and "different" in a["note"]


def test_model_fills_in_when_rules_cannot_read(monkeypatch):
    spec = {"metric": "max", "field": "last", "symbols": ["FLUX"], "from_seq": None,
            "to_seq": None, "last_n": None}
    monkeypatch.setattr(ask, "propose", lambda q, v="": {"spec": spec, "tier": "free", "model": "m",
                                                          "label": "", "raw": "{}"})
    a = ask.answer("Where did FLUX top out?", TICKS)
    assert a["status"] == "answered" and "rules could not read" in a["read_by"]


def test_unreadable_when_nothing_reads_it():
    assert ask.answer("Is DUNE trading normally?", TICKS, use_model=False)["status"] == "unread"


def test_model_json_extraction_is_tolerant_but_strict_on_content(monkeypatch):
    monkeypatch.setattr(ask.llm, "chat", lambda *a, **k: {
        "text": 'Sure: {"metric":"max","symbols":["NOPE"]}', "tier": "fallback", "model": "m",
        "label": ""})
    assert "failed validation" in ask.propose("x")["error"]


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_gateway_busy_reply_is_retried_then_succeeds(monkeypatch):
    import io
    import json
    import urllib.error

    from feedlab import llm

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    class Ok:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "hi"}}], "x_tier": "fallback"}
                              ).encode()

    def fake(req, timeout=0):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "10"},
                                         io.BytesIO(b'{"error":{"retryable":true}}'))
        return Ok()

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.chat("s", "p")["text"] == "hi" and len(calls) == 2
