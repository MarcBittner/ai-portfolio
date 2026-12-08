import urllib.error

import pytest

from structft import llm

REQ = llm.Request("s", [{"role": "user", "content": "hi"}], "ticket", "Ticket TCK-1")


def _http(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


def _ok(content):
    return {"choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 2}}


def test_offline_default_order():
    assert llm.resolve_order("auto") == ["offline"]


def test_auto_order_with_keys(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "auto")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "k2")
    assert llm.resolve_order("auto") == ["anthropic", "openrouter", "offline"]


@pytest.mark.parametrize("code", [404, 429])
def test_openrouter_tries_next_slug_on_404_429(monkeypatch, code):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    calls = []

    def post(url, payload, headers=None):
        calls.append(payload["model"])
        if len(calls) == 1:
            raise _http(code)
        return _ok("{}")

    monkeypatch.setattr(llm, "_post", post)
    c = llm.complete(REQ, "openrouter")
    assert calls == llm.free_slugs()[:2]
    assert c.provider == "openrouter" and c.model == llm.free_slugs()[1] and c.cost_usd == 0
    assert c.fallbacks == [f"{llm.free_slugs()[0]}: HTTP {code}"]


def test_all_slugs_failing_falls_back_to_offline(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setattr(llm, "_post", lambda *a, **k: (_ for _ in ()).throw(_http(404)))
    c = llm.complete(REQ, "openrouter")
    assert c.provider == "offline" and len(c.fallbacks) == 4


def test_free_slugs_are_the_documented_three():
    assert llm.free_slugs() == [
        "nvidia/nemotron-3.5-lightning:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "google/gemma-4-26b-a4b-it:free"]


def test_anthropic_cost_is_priced(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(llm, "_post", lambda *a, **k: {
        "content": [{"type": "text", "text": "{}"}],
        "usage": {"input_tokens": 1_000_000, "output_tokens": 1_000_000}})
    assert llm.complete(REQ, "anthropic").cost_usd == 6.0


def test_never_raises_on_provider_failure(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(llm, "_post", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    assert llm.complete(REQ, "anthropic").provider == "offline"
