import asyncio

import pytest
from fastapi.testclient import TestClient

from crawl import diagnose, quality
from crawl.api import app
from crawl.crawler import crawl
from crawl.evaluate import evaluate

TICK = 0.02


@pytest.fixture(scope="module")
def polite():
    return asyncio.run(crawl(True, tick=TICK))


def host(result, name):
    return next(h for h in result["hosts"] if h["host"] == name)


def test_rate_limited_host_is_fully_collected_without_a_ban(polite):
    h = host(polite, "busy-registry.example")
    assert not h["banned"] and h["collected"] == h["pages"]


def test_backpressure_bounds_the_writer_queue(polite):
    assert 0 < polite["peak_queue"] <= polite["queue_limit"]


def test_retries_recover_503s(polite):
    h = host(polite, "flaky-listings.example")
    assert polite["retries"] > 0 and h["collected"] == h["pages"]


def test_login_redirect_opens_the_circuit_after_one_hit(polite):
    h = host(polite, "members-only.example")
    assert h["circuit"] == "open" and h["statuses"]["302"] == 1


def test_naive_crawl_gets_banned_and_queues_more(polite):
    naive = asyncio.run(crawl(False, tick=TICK))
    assert "busy-registry.example" in naive["banned"]
    assert naive["peak_queue"] > polite["peak_queue"]


def test_gate_holds_a_silent_redesign(polite):
    q = quality.report(polite["records"])
    s = next(s for s in q["sources"] if s["host"] == "redesigned-profiles.example")
    assert s["coverage"] == 1 and s["decision"] == "hold" and s["fill"]["employees"] < 0.95


WIRE = ["GET https://x.example/a", "dns: response NXDOMAIN"]


@pytest.mark.parametrize("answer", [
    "it is probably DNS",
    '{"cause": "gremlins", "evidence": "dns: response NXDOMAIN"}',
    '{"cause": "dns", "evidence": "packet loss 40%"}',
    '{"cause": "upstream_error", "evidence": "dns: response NXDOMAIN"}',
])
def test_unsupported_model_answers_are_rejected(monkeypatch, answer):
    monkeypatch.setattr(diagnose, "gateway_chat", lambda *a, **k: {"text": answer, "ms": 1})
    d = diagnose.diagnose(WIRE)
    assert d["source"] == "rules" and d["cause"] == "dns" and not d["model"]["used"]


def test_supported_model_answer_is_used(monkeypatch):
    monkeypatch.setattr(diagnose, "gateway_chat",
                        lambda *a, **k: {"text": '{"cause": "dns", "evidence": "dns: response NXDOMAIN"}', "ms": 1})
    assert diagnose.diagnose(WIRE)["model"]["used"]


def test_eval_passes():
    result = evaluate()
    assert result["passed"] == result["total"], result


def test_api():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert c.get("/").status_code == 200
    r = c.post("/api/crawl").json()
    assert r["quality"]["held"] and r["failures"]
    assert c.post("/api/diagnose", json={"wire": WIRE}).json()["cause"] == "dns"
    assert c.post("/api/crawl?workers=999").status_code == 422
