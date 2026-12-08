import pytest

from llm_gateway import freepath as fp

MSG = [{"role": "user", "content": "hi"}]


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(fp, "limiter", fp.Limiter())
    monkeypatch.setattr(fp, "cache", fp.Cache())
    monkeypatch.setattr(fp, "KEYS", [])
    monkeypatch.setattr(fp, "FALLBACK_URL", "")


def test_offline_when_nothing_configured():
    r = fp.complete(MSG, "v1")
    assert r["tier"] == "offline" and "[offline]" in r["text"]


def test_free_then_cache(monkeypatch):
    calls = []
    monkeypatch.setattr(fp, "KEYS", ["k"])

    def post(url, payload, key=None):
        calls.append(url)
        return {"model": "m:free", "choices": [{"message": {"content": "hello"}}]}

    monkeypatch.setattr(fp, "_post", post)
    a = fp.complete(MSG, "v1")
    b = fp.complete(MSG, "v1")
    assert a["tier"] == "free" and not a["cached"]
    assert b["cached"] and b["text"] == "hello" and len(calls) == 1


def test_fallback_when_free_spent(monkeypatch):
    monkeypatch.setattr(fp, "KEYS", ["k"])
    monkeypatch.setattr(fp, "UPSTREAM_DAILY", 0)
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://x")
    monkeypatch.setattr(fp, "_post", lambda u, p, key=None: {"choices": [{"message": {"content": "small"}}]})
    r = fp.complete(MSG, "v1")
    assert r["tier"] == "fallback" and "small fallback model" in r["label"]


def test_visitor_limit_only_gates_openrouter(monkeypatch):
    calls = []
    monkeypatch.setattr(fp, "KEYS", ["k"])
    monkeypatch.setattr(fp, "VISITOR_HOURLY", 2)
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://x")

    def post(url, payload, key=None):
        calls.append(url)
        return {"model": "m", "choices": [{"message": {"content": "t"}}]}

    monkeypatch.setattr(fp, "_post", post)
    tiers = [fp.complete([{"role": "user", "content": f"q{i}"}], "v1")["tier"] for i in range(5)]
    assert tiers == ["free", "free", "fallback", "fallback", "fallback"]
    assert all(fp.complete(MSG, "v1")["limit"] is None for _ in range(3))


def test_fallback_never_visitor_limited(monkeypatch):
    monkeypatch.setattr(fp, "VISITOR_HOURLY", 0)
    monkeypatch.setattr(fp, "VISITOR_DAILY", 0)
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://x")
    monkeypatch.setattr(fp, "_post", lambda u, p, key=None: {"choices": [{"message": {"content": "s"}}]})
    for i in range(15):
        r = fp.complete([{"role": "user", "content": f"q{i}"}], "same-ip")
        assert r["tier"] == "fallback" and r["limit"] is None


def test_gate_caps_concurrency_and_queue():
    import threading
    g = fp.Gate(1, 1, 0.3)
    assert g.acquire()
    res = []
    t = threading.Thread(target=lambda: res.append(g.acquire()))
    t.start()
    import time
    time.sleep(0.05)
    assert g.acquire() is False
    t.join()
    assert res == [False]
    g.release()
    assert g.acquire()


def test_fallback_busy_returns_limit(monkeypatch):
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://x")
    monkeypatch.setattr(fp, "fallback_gate", fp.Gate(1, 0, 0))
    assert fp.fallback_gate.acquire()
    r = fp.complete(MSG, "v1")
    assert r["limit"] == "busy" and r["tier"] == "limited"


def test_prompt_cap():
    with pytest.raises(ValueError):
        fp.complete([{"role": "user", "content": "x" * 9000}], "v1")


def test_endpoint_429_when_busy(monkeypatch):
    from fastapi.testclient import TestClient

    from llm_gateway.api import app
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://x")
    monkeypatch.setattr(fp, "fallback_gate", fp.Gate(1, 0, 0))
    fp.fallback_gate.acquire()
    r = TestClient(app).post("/v1/chat/completions", json={"messages": MSG})
    assert r.status_code == 429 and r.json()["error"]["limit"] == "busy"


def test_429_exhausts_upstream(monkeypatch):
    import urllib.error
    monkeypatch.setattr(fp, "KEYS", ["k"])

    def post(url, payload, key=None):
        raise urllib.error.HTTPError(url, 429, "limit", {}, None)

    monkeypatch.setattr(fp, "_post", post)
    assert fp.complete(MSG, "v1")["tier"] == "offline"
    assert fp.limiter.take_upstream() is False
