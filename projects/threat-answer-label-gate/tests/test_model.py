import json

import httpx
import pytest

from answergate import model
from answergate.gate import label
from answergate.sample import CASES, NEWEST, pack

CASE = next(c for c in CASES if c["id"] == "gateway-done")
TEXTS = {"A": CASE["a"], "B": CASE["b"]}
CLOSING = "Once the boxes have rebooted on that build, you can close the ticket."


def read(items, texts=TEXTS):
    return model.read(CASE["question"], texts, pack(), call=lambda prompt: (json.dumps(items), "test model"))


def ids():
    return {t: i for i, (_, t) in model.unread(CASE["question"], TEXTS, pack()).items()}


def test_a_claim_the_rules_missed_is_added_and_judged_by_code():
    out = read([{"s": ids()[CLOSING], "quote": "you can close the ticket", "kind": "nothing_more_to_do", "value": ""}])
    assert out["used"] and len(out["claims"]) == 1
    d = {
        "question": CASE["question"],
        "a": CASE["a"],
        "b": CASE["b"],
        "as_of": NEWEST,
        "choice": "B",
        "note": "",
        "rulings": [],
        "pinned": False,
        "scores": {"A": {"accuracy": 1, "usefulness": 1}, "B": {"accuracy": 5, "usefulness": 5}},
    }
    before = label(d, pack())["check"]["answers"]["A"]["counts"]["critical"]
    after = label(d | {"model_claims": out["claims"]}, pack())["check"]["answers"]["A"]
    assert after["counts"]["critical"] == before + 1
    assert [f["verdict"] for f in after["findings"] if f["found_by"] == "model"] == ["disagree"]


@pytest.mark.parametrize(
    "change, why",
    [
        ({"quote": "you may ignore this"}, "not in the answer"),
        ({"kind": "patched"}, "not a kind"),
        ({"kind": "safe_version", "value": "7.4.3"}, "version is not in"),
        ({"kind": "exploited"}, "about attacks"),
    ],
)
def test_a_proposal_that_does_not_fit_the_text_is_refused(change, why):
    item = {"s": ids()[CLOSING], "quote": "you can close the ticket", "kind": "nothing_more_to_do", "value": ""}
    out = read([item | change])
    assert out["claims"] == [] and why in out["refused"][0]["why"]


def test_the_model_cannot_overwrite_a_sentence_the_rules_read():
    text = {"A": "7.4.2 is still vulnerable to this. Reboot the boxes.", "B": ""}
    item = {"answer": "A", "quote": "7.4.2 is still", "kind": "safe_version", "value": "7.4.2"}
    assert model.accept(item, CASE["question"], text, pack())[1] == "the rules already read this sentence"


@pytest.mark.parametrize("reply", ["I cannot help.", "[{", '{"s": 1}', "[1, null]", ""])
def test_a_useless_reply_leaves_the_rules_result(reply):
    out = model.read(CASE["question"], TEXTS, pack(), call=lambda p: (reply, "m"))
    assert out["claims"] == []


def test_no_model_and_a_dead_model_say_so(monkeypatch):
    assert "No model is connected" in model.read(CASE["question"], TEXTS, pack())["note"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    out = model.read(CASE["question"], TEXTS, pack())
    assert not out["used"] and "rules only" in out["note"]


def test_the_hourly_limit_stops_calls(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(model, "CALLS_PER_HOUR", 0)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: pytest.fail("called"))
    assert "limit" in model.read(CASE["question"], TEXTS, pack())["note"]


@pytest.mark.parametrize(
    "text, quote, kind, value",
    [
        ("The vendor first said it was fixed in 7.4.2, but that was wrong.", "it was fixed in 7.4.2", "safe_version", "7.4.2"),
        ("Although no exploitation was known in May, it is now actively exploited.", "no exploitation was known", "not_exploited", ""),
        ("Is build 7.4.2 the safe one?", "build 7.4.2 the safe one", "safe_version", "7.4.2"),
    ],
)
def test_a_model_cannot_turn_a_report_a_contrast_or_a_question_into_a_claim(text, quote, kind, value):
    claim, why = model.accept({"answer": "A", "quote": quote, "kind": kind, "value": value}, "CVE-2026-990014?", {"A": text}, pack())
    assert claim is None and why
