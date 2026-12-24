import asyncio

import httpx
import pytest
from facts import GOOD, facts

from prioritydesk import main, readout


def call(method: str, path: str, **kw) -> httpx.Response:
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(main.app), base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    readout.calls.clear()


def model(monkeypatch, answer):
    async def fake(f):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(readout, "ask", fake)


def test_health():
    assert call("GET", "/health").status_code == 200


def test_without_a_model_the_rules_answer_and_say_so():
    r = call("POST", "/api/readout", json=facts()).json()
    assert r["source"] == "rules"
    assert "No model" in r["why"]


def test_a_checked_model_text_is_used(monkeypatch):
    model(monkeypatch, GOOD)
    assert call("POST", "/api/readout", json=facts()).json() == {"source": "model", "why": "", "text": GOOD}


def test_a_model_that_invents_a_number_is_replaced(monkeypatch):
    model(monkeypatch, GOOD.replace("230 clicks", "9,999 clicks"))
    r = call("POST", "/api/readout", json=facts()).json()
    assert r["source"] == "rules"
    assert "9,999" in r["why"]
    assert "9,999" not in r["text"]


@pytest.mark.parametrize("error", [httpx.ConnectError("gone"), httpx.ReadTimeout("slow"), KeyError("choices")])
def test_a_model_that_is_gone_never_breaks_the_answer(monkeypatch, error):
    model(monkeypatch, error)
    r = call("POST", "/api/readout", json=facts())
    assert r.status_code == 200
    assert r.json()["source"] == "rules"


def test_visitors_together_cannot_run_up_model_calls(monkeypatch):
    model(monkeypatch, GOOD)
    monkeypatch.setattr(readout, "HOURLY_CALLS", 2)
    sources = [call("POST", "/api/readout", json=facts()).json()["source"] for _ in range(3)]
    assert sources == ["model", "model", "rules"]


def test_bad_or_huge_input_is_refused():
    assert call("POST", "/api/readout", json={"period": "x"}).status_code == 422
    assert call("POST", "/api/readout", json=facts(period="x" * 5000)).status_code == 422
    assert call("POST", "/api/readout", content=b"x" * 100_000).status_code == 413
