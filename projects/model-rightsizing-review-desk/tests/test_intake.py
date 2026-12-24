import httpx
import pytest

from rightsizing import intake

TEXT = """We want to launch the branch visit planner in April. We expect 180 requests a minute at peak.
A typical prompt is 1,900 tokens, the longest 5% reach 4,200 tokens, and answers run to about 240 tokens.
Customers should see the first word within 2.5 seconds, with no more than 45 ms between words after that.
Please reserve 12 H100s. Finance puts the benefit at $1.1m a year."""


def test_rules_read_the_sample_request():
    out = intake.read(TEXT)
    assert out["source"] == "rules" and out["missing"] == []
    assert {k: v["value"] for k, v in out["fields"].items()} == {
        "peak_rps": 3, "prompt": 1900, "prompt_p95": 4200, "output": 240, "first_word_ms": 2500, "gap_ms": 45,
        "asked": 12, "value_per_week": 21154}


def test_rules_leave_out_what_the_text_does_not_say():
    out = intake.read("We need 8 GPUs for a new helper. It has a budget of $50,000 and answers are 300 tokens.")
    assert set(out["fields"]) == {"asked", "output"}
    assert "Requests a second at peak" in out["missing"]


@pytest.mark.parametrize("text, kind, value", [
    ("90 calls per minute", "rate", 1.5), ("7,200 requests an hour", "rate", 2), ("12 rps", "rate", 12),
    ("6k tokens", "tokens", 6000), ("1.5 s", "time", 1500), ("0.8 seconds", "time", 800), ("16 x H100", "gpus", 16),
    ("$45k a week", "money", 45_000), ("$520,000 per year", "money", 10_000)])
def test_units(text, kind, value):
    assert [q[0] for q in intake.quantities(text, kind)] == [pytest.approx(value)]


def model(answer):
    return lambda text: (answer, "test model")


def test_model_numbers_need_their_words():
    out = intake.read(TEXT, model({
        "peak_rps": {"value": 3, "quote": "180 requests a minute"},
        "prompt": {"value": 2500, "quote": "typical prompt is 1,900 tokens"},
        "output": {"value": 240, "quote": "answers are always 240 tokens"},
        "gap_ms": {"value": 45, "quote": "45 ms"}, "asked": {"value": True, "quote": "12 H100s"},
        "first_word_ms": None, "extra": {"value": 1, "quote": "x"}}))
    assert out["source"] == "model" and set(out["fields"]) == {"peak_rps", "gap_ms"}
    assert len(out["dropped"]) == 3


def test_swapped_prompt_lengths_are_not_accepted():
    out = intake.read(TEXT, model({"prompt": {"value": 4200, "quote": "4,200 tokens"},
                                   "prompt_p95": {"value": 1900, "quote": "1,900 tokens"}}))
    assert not out["fields"] and "shorter" in out["dropped"][0]


@pytest.mark.parametrize("error", [httpx.ReadTimeout("slow"), ValueError("not json"), KeyError("choices")])
def test_a_failing_model_falls_back_to_the_rules(error):
    def ask(text):
        raise error

    out = intake.read(TEXT, ask)
    assert out["source"] == "rules" and "did not give a usable answer" in out["note"] and out["missing"] == []


def test_an_answer_that_is_not_an_object_falls_back():
    assert intake.read(TEXT, model(["peak"]))["source"] == "rules"


def test_a_silent_model_address_is_given_up_quickly(monkeypatch):
    asked = {}

    def post(url, **kw):
        asked.update(kw)
        raise httpx.ConnectTimeout("silent")

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(httpx, "post", post)
    assert intake.read(TEXT)["source"] == "rules"
    assert asked["timeout"].connect <= 5 and asked["timeout"].read <= 20
