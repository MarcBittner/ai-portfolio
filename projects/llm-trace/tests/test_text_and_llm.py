import math
import urllib.error

import pytest

from llmtrace import llm
from llmtrace.text import estimate_tokens, percentile, token_f1


def test_token_f1_hand_checked():
    assert token_f1("a b c", "a b d") == pytest.approx(2 / 3)
    assert token_f1("a b", "a b c d") == pytest.approx(2 * 1.0 * 0.5 / 1.5)
    assert token_f1("x", "y") == 0.0
    assert token_f1("", "y") == 0.0


def test_percentile_linear_interpolation():
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile([1, 2, 3, 4], 95) == pytest.approx(3.85)
    assert percentile([7], 95) == 7
    assert percentile([], 50) == 0.0


def test_estimate_tokens():
    assert estimate_tokens("abcdefgh") == 2
    assert estimate_tokens("abcdefghi") == 3
    assert estimate_tokens("") == 0


def test_offline_latency_model_hand_checked():
    r = llm.complete("Document: One two three. Four five six.", "sys",
                     "offline", max_tokens=256)
    expect = 40 + 0.05 * r.input_tokens + 0.8 * r.output_tokens
    assert math.isclose(r.latency_ms, expect, abs_tol=1e-3)
    assert r.latency_source == "simulated" and r.provider == "offline"


def _http(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


def test_openrouter_404_and_429_try_the_next_slug(monkeypatch):
    monkeypatch.setattr(llm, "OPENROUTER_API_KEY", "k")
    seen = []

    def fake(base, key, model, system, prompt, max_tokens):
        seen.append(model)
        if len(seen) == 1:
            raise _http(404)
        if len(seen) == 2:
            raise _http(429)
        return {"text": "ok", "in": 11, "out": 3, "finish": "stop"}

    monkeypatch.setattr(llm, "_openai_compatible", fake)
    r = llm.complete("hi", provider="openrouter")
    assert seen == ["nvidia/nemotron-3.5-lightning:free",
                    "nvidia/nemotron-3-ultra-550b-a55b:free",
                    "google/gemma-4-26b-a4b-it:free"]
    assert r.provider == "openrouter" and r.model == seen[2]
    assert (r.input_tokens, r.output_tokens, r.latency_source) == (11, 3, "measured")
    assert len(r.fallbacks) == 2


def test_openrouter_exhausted_falls_to_offline(monkeypatch):
    monkeypatch.setattr(llm, "OPENROUTER_API_KEY", "k")
    monkeypatch.setattr(llm, "_openai_compatible",
                        lambda *a, **k: (_ for _ in ()).throw(_http(429)))
    r = llm.complete("Document: Hello there. Bye now.", provider="openrouter")
    assert r.provider == "offline"
    assert any("HTTP 429" in f for f in r.fallbacks)


def test_openrouter_other_error_does_not_burn_the_remaining_slugs(monkeypatch):
    monkeypatch.setattr(llm, "OPENROUTER_API_KEY", "k")
    calls = []

    def fake(*a, **k):
        calls.append(a[2])
        raise _http(500)

    monkeypatch.setattr(llm, "_openai_compatible", fake)
    assert llm.complete("x", provider="openrouter").provider == "offline"
    assert len(calls) == 1


def test_auto_order_is_local_then_paid_then_free_then_offline(monkeypatch):
    monkeypatch.setattr(llm, "LLM_MODE", "auto")
    assert llm._resolve_order("auto") == ["ollama", "offline"]
    monkeypatch.setattr(llm, "ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(llm, "OPENROUTER_API_KEY", "k")
    assert llm._resolve_order("auto") == ["ollama", "anthropic", "openrouter", "offline"]


def test_paid_usage_is_taken_from_the_response(monkeypatch):
    monkeypatch.setattr(llm, "ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(llm, "_anthropic", lambda *a: {
        "text": "t", "in": 1000, "out": 200, "finish": "length"})
    r = llm.complete("p", provider="anthropic")
    assert (r.input_tokens, r.output_tokens, r.finish_reason) == (1000, 200, "length")
