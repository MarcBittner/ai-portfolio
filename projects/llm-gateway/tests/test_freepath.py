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


def test_visitor_limit_and_cache_exempt(monkeypatch):
    monkeypatch.setattr(fp, "VISITOR_HOURLY", 2)
    for i in range(2):
        fp.complete([{"role": "user", "content": f"q{i}"}], "v1")
    r = fp.complete([{"role": "user", "content": "q9"}], "v1")
    assert r["limit"] == "hourly" and r["tier"] == "limited"
    assert fp.complete(MSG, "v2")["limit"] is None


def test_prompt_cap():
    with pytest.raises(ValueError):
        fp.complete([{"role": "user", "content": "x" * 9000}], "v1")


def test_endpoint_429(monkeypatch):
    from fastapi.testclient import TestClient

    from llm_gateway.api import app
    monkeypatch.setattr(fp, "VISITOR_HOURLY", 0)
    r = TestClient(app).post("/v1/chat/completions", json={"messages": MSG})
    assert r.status_code == 429 and r.json()["error"]["limit"] == "hourly"


def test_429_exhausts_upstream(monkeypatch):
    import urllib.error
    monkeypatch.setattr(fp, "KEYS", ["k"])

    def post(url, payload, key=None):
        raise urllib.error.HTTPError(url, 429, "limit", {}, None)

    monkeypatch.setattr(fp, "_post", post)
    assert fp.complete(MSG, "v1")["tier"] == "offline"
    assert fp.limiter.take_upstream() is False
