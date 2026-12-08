"""Full real-path proxy tests with a *simulated* provider, so the observe →
shadow-judge → generate-rules → route → savings flow is exercised deterministically
without a network or a live model."""

import pytest

import arbiter.providers as providers
from arbiter.providers import Completion
from arbiter.proxy import Proxy
from arbiter.registry import Registry
from arbiter.rules import RouteConfig, Ruleset, generate_rules
from arbiter.store import Store


@pytest.fixture
def simulated(monkeypatch):
    """anthropic + openai 'reachable'; every model returns the same good answer,
    and the judge model returns a high score — so cheaper models retain quality."""
    monkeypatch.setattr(providers, "available",
                        lambda p: p in ("anthropic", "openai"))

    def fake_call(model, messages, *, max_tokens=1024, temperature=0.0,
                  json_mode=False, cache_prefix=False):
        sys = " ".join(m.get("content") or "" for m in messages
                       if m.get("role") == "system")
        if "evaluation judge" in sys:
            return Completion('{"score": 0.96, "reason": "equivalent"}', model.id,
                              model.provider, 50, 20, 5.0)
        return Completion("The answer is 42.", model.id, model.provider, 120, 30, 9.0)

    monkeypatch.setattr(providers, "call", fake_call)


def _proxy(mode="observe"):
    reg = Registry()
    cfg = RouteConfig(mode=mode, floor=0.9, min_samples=1)
    store = Store(":memory:")
    return Proxy(reg, cfg, Ruleset(), store, default_model="local"), store, cfg


def _msg(text):
    return [{"role": "user", "content": text}]


def test_observe_serves_baseline_and_measures_quality(simulated):
    proxy, store, cfg = _proxy("observe")
    out = proxy.handle("claude-opus-4-8", _msg("classify this ticket as bug"))
    assert out["arbiter"]["served_model"] == "claude-opus-4-8"  # baseline served
    assert out["arbiter"]["strategy"] == "observe"
    assert out["arbiter"]["shadow"]  # candidates were judged
    stats = store.quality_stats()
    assert stats and all(s["retained"] >= 0.9 for s in stats)


def test_route_picks_cheaper_and_saves(simulated):
    proxy, store, cfg = _proxy("observe")
    for _ in range(3):
        proxy.handle("claude-opus-4-8", _msg("classify this ticket as a bug report"))
    rules = generate_rules(store.quality_stats(), proxy.reg, cfg)
    assert rules, "should generate at least one routing rule"
    proxy.ruleset.replace(rules)
    cfg.mode = "route"
    cfg.response_cache = False  # isolate the routing decision from cache hits
    out = proxy.handle("claude-opus-4-8", _msg("classify a freshly arrived ticket"))
    rl = out["arbiter"]
    assert rl["strategy"] == "route"
    assert rl["served_model"] != "claude-opus-4-8"
    assert rl["saved"] > 0
    assert rl["served_cost"] < rl["baseline_cost"]


def test_response_cache_hit(simulated):
    proxy, store, cfg = _proxy("observe")
    proxy.handle("claude-opus-4-8", _msg("a stable deterministic prompt"))
    out2 = proxy.handle("claude-opus-4-8", _msg("a stable deterministic prompt"))
    assert out2["arbiter"]["strategy"] == "response-cache"
    assert out2["arbiter"]["cache_hit"] is True
    assert proxy.response_cache.stats()["hits"] >= 1


def test_offline_when_no_provider(monkeypatch):
    monkeypatch.setattr(providers, "available", lambda p: False)
    proxy, store, cfg = _proxy("observe")
    out = proxy.handle("claude-opus-4-8", _msg("hello"))
    # no real model -> nothing spent or saved, quality not measured
    assert out["arbiter"]["served_model"] == "offline"
    assert out["arbiter"]["saved"] == 0.0
    assert store.quality_stats() == []


def _standin_env(monkeypatch, calls):
    monkeypatch.setattr(providers, "available", lambda p: p == "openrouter")

    def fake_call(model, messages, *, max_tokens=1024, temperature=0.0,
                  json_mode=False, cache_prefix=False):
        calls.append(model.id)
        sys = " ".join(m.get("content") or "" for m in messages
                       if m.get("role") == "system")
        if "evaluation judge" in sys:
            return Completion('{"score": 0.97, "reason": "equivalent"}', model.id,
                              model.provider, 50, 20, 5.0)
        return Completion("The answer is 42.", model.id, model.provider, 120, 30, 9.0)

    monkeypatch.setattr(providers, "call", fake_call)


def test_standin_prices_at_list_and_never_saves_on_passthrough(monkeypatch):
    calls: list[str] = []
    _standin_env(monkeypatch, calls)
    proxy, store, cfg = _proxy("observe")
    stand = proxy.reg.get("gemma-free")
    out = proxy.handle("claude-sonnet-4-6", _msg("hello"), standin=stand)
    a = out["arbiter"]
    assert a["served_model"] == "claude-sonnet-4-6"
    assert a["baseline_cost"] > 0 and a["served_cost"] == a["baseline_cost"]
    assert a["saved"] == 0
    assert "claude-sonnet-4-6" not in calls


def test_standin_candidate_is_never_the_standin(monkeypatch):
    calls: list[str] = []
    _standin_env(monkeypatch, calls)
    proxy, store, cfg = _proxy("observe")
    stand = proxy.reg.get("gemma-free")
    proxy.handle("claude-sonnet-4-6", _msg("classify this ticket as bug"),
                 standin=stand, measure=True)
    cands = {s["candidate_model"] for s in store.quality_stats()}
    assert cands == {"gemma-4-free"}


def test_replay_makes_no_provider_call(monkeypatch):
    calls: list[str] = []
    _standin_env(monkeypatch, calls)
    proxy, store, cfg = _proxy("observe")
    stand = proxy.reg.get("gemma-free")
    proxy.handle("claude-sonnet-4-6", _msg("classify this ticket as bug"),
                 standin=stand, measure=True)
    n = len(calls)
    out = proxy.handle("claude-sonnet-4-6", _msg("classify this other ticket as bug"),
                       standin=stand, replay=True)
    assert len(calls) == n
    assert out["arbiter"]["real_model"] is True


def test_gateway_provider_availability_and_call(monkeypatch):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            body = json.dumps({"choices": [{"message": {"content": "hi"}}],
                               "model": "qwen2.5-3b-instruct", "x_tier": "fallback",
                               "x_label": "small CPU model",
                               "usage": {"prompt_tokens": 3, "completion_tokens": 1}}
                              ).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        assert not providers.available("gateway")
        monkeypatch.setattr(providers, "_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
        assert providers.available("gateway")
        c = providers.call(Registry().get("gateway-free"),
                           [{"role": "user", "content": "x"}])
        assert c.text == "hi" and (c.in_tokens, c.out_tokens) == (3, 1)
        assert providers.last_gateway_tier == (
            "fallback: qwen2.5-3b-instruct (small CPU model)")
    finally:
        srv.shutdown()
