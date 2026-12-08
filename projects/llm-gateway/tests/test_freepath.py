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


def _lanes(monkeypatch):
    seen = []

    def post(u, p, key=None):
        seen.append((u, p["model"]))
        return {"choices": [{"message": {"content": "ok " + p["model"]}}]}
    monkeypatch.setattr(fp, "_post", post)
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://big")
    monkeypatch.setattr(fp, "SMALL_URL", "http://small")
    monkeypatch.setattr(fp, "FALLBACK_MODEL", "qwen2.5-3b-instruct")
    return seen


def test_short_tasks_use_small_lane(monkeypatch):
    seen = _lanes(monkeypatch)
    short = fp.complete([{"role": "user", "content": "label this"}], "v", max_tokens=40)
    long_ = fp.complete([{"role": "user", "content": "explain this"}], "v", max_tokens=300)
    unset = fp.complete([{"role": "user", "content": "explain that"}], "v")
    assert short["model"] == "qwen2.5-1.5b-instruct" and long_["model"] == "qwen2.5-3b-instruct"
    assert unset["model"] == "qwen2.5-3b-instruct"
    assert [u for u, _ in seen] == ["http://small/v1/chat/completions", "http://big/v1/chat/completions",
                                    "http://big/v1/chat/completions"]


def test_small_lane_down_falls_to_big(monkeypatch):
    import urllib.error
    _lanes(monkeypatch)
    real = fp._post

    def post(u, p, key=None):
        if u.startswith("http://small"):
            raise urllib.error.URLError("down")
        return real(u, p, key)
    monkeypatch.setattr(fp, "_post", post)
    r = fp.complete(MSG, "v", max_tokens=20)
    assert r["tier"] == "fallback" and r["model"] == "qwen2.5-3b-instruct"


def test_fallback_answers_are_cached(monkeypatch):
    seen = _lanes(monkeypatch)
    a = fp.complete(MSG, "v", max_tokens=30)
    b = fp.complete(MSG, "other", max_tokens=30)
    assert not a["cached"] and b["cached"] and b["text"] == a["text"] and len(seen) == 1


def test_cache_persists_to_file(tmp_path):
    f = str(tmp_path / "c.json")
    c = fp.Cache(path=f)
    c.put("k", {"text": "t"})
    assert fp.Cache(path=f).get("k") == {"text": "t"}


def test_busy_body_is_retryable(monkeypatch):
    from fastapi.testclient import TestClient

    from llm_gateway.api import app
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://x")
    monkeypatch.setattr(fp, "fallback_gate", fp.Gate(1, 0, 0))
    fp.fallback_gate.acquire()
    r = TestClient(app).post("/v1/chat/completions", json={"messages": MSG})
    assert r.headers["retry-after"] == "10" and r.json()["error"]["retryable"] is True


def test_lane_timeout_is_busy_not_offline(monkeypatch):
    def post(u, p, key=None):
        raise TimeoutError("slow")
    monkeypatch.setattr(fp, "_post", post)
    monkeypatch.setattr(fp, "FALLBACK_URL", "http://big")
    r = fp.complete(MSG, "v")
    assert r["limit"] == "busy" and r["tier"] == "limited"
