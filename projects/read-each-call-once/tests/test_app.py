import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from callread import main, model
from callread.desk import calls, version

FACTS = [f.model_dump() for f in version("3").facts]
OWN = "Agent: A new valve is 90 dollars.\nCaller: Good, my card is 4242 4242 4242 4242.\nAgent: You're booked for Monday."


@pytest.fixture
def client(monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(main, "cap", model.DayCap(100))
    return TestClient(main.app)


def gateway(monkeypatch, reply):
    """Puts a stand-in behind the gateway address and keeps what was sent to it."""
    sent, real = [], httpx.AsyncClient

    def answer(request):
        sent.append(json.loads(request.content))
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/v1")
    monkeypatch.setattr(model.httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(answer), **k))
    return sent


def test_health_and_nothing_is_stored(client):
    assert client.get("/health").json() == {"ok": True}
    assert client.post("/api/desk", json={}).headers["cache-control"] == "private, no-store"
    assert client.post("/api/desk", json={"on": ["ads"]}).headers["cache-control"] == "private, no-store"


def test_the_guided_path_over_http(client):
    v = client.post("/api/desk", json={}).json()["versions"]
    one = client.post("/api/release", json={"draft": v["1"]}).json()
    assert one["state"]["on"] == ["ads", "forecast", "score"]
    assert client.post("/api/release", json={**one["state"], "draft": v["2"]}).status_code == 409
    two = client.post("/api/release", json={**one["state"], "draft": v["3"]}).json()
    assert len(two["state"]["on"]) == 4 and two["desk"]["bill"]["live"] < one["desk"]["bill"]["live"] < two["desk"]["bill"]["today"]
    assert round(one["desk"]["bill"]["live"]) == 208
    assert round(two["desk"]["bill"]["today"]) == 441 and round(two["desk"]["bill"]["live"]) == 141
    got = client.post("/api/contract", json=two["state"]).json()
    assert len(got["used_by"]) == 4 and len(got["used_by"][0]["calls_that_must_stay_right"]) == 24
    assert client.post("/api/contract", json={}).status_code == 409


def test_own_call_without_a_model(client):
    got = client.post("/api/read", json={"facts": FACTS, "text": OWN, "features": [{"name": "Paid", "rule": "fee_paid"}]}).json()
    assert got["read"]["by"] == "phrases" and "No model" in got["why"]
    assert got["answers"] == {"ads": True, "score": False, "forecast": True, "followup": False, "live": False, "feature-0": False}
    assert "4242" not in json.dumps(got)


def test_own_call_with_a_model(client, monkeypatch):
    says = {"agreed_time": {"yes": True, "line": 2, "quote": "booked for Monday"}, "fee_paid": {"yes": True, "line": 2, "quote": "the payment went through"},
            **{n: {"yes": False} for n in ("price_given", "cancelled", "callback_wanted", "no_contact", "emergency")}}
    sent = gateway(monkeypatch, "```json\n" + json.dumps({"facts": says}) + "\n```")
    got = client.post("/api/read", json={"facts": FACTS, "text": OWN}).json()
    assert got["read"]["by"] == "model" and got["read"]["facts"]["fee_paid"]["value"] is None
    assert got["answers"]["ads"] is True and got["answers"]["score"] is None
    assert "4242" not in json.dumps(sent)
    state = {"draft": {"facts": FACTS, "reads": {"1": got["read"]}}}
    assert client.post("/api/desk", json=state).json()["draft"]["by_model"] == 1


@pytest.mark.parametrize("reply", [
    "", "no json", "[]", "{}", '{"facts": 3}', '{"facts": {"agreed_time": "yes"}}', "{" * 3000 + "}" * 3000,
    httpx.Response(500), httpx.Response(200, json=[]), httpx.Response(200, json={"choices": [{"message": {"content": None}}]}),
    httpx.Response(200, text="<html>"), httpx.ReadTimeout("slow"), httpx.ConnectError("gone"),
])
def test_a_failing_model_is_named_and_replaced(client, monkeypatch, reply):
    gateway(monkeypatch, reply)
    got = client.post("/api/read", json={"facts": FACTS, "sample": 1}).json()
    assert got["read"]["by"] == "phrases" and "did not answer" in got["why"]


def test_the_day_limit(client, monkeypatch):
    sent = gateway(monkeypatch, "{}")
    monkeypatch.setattr(main, "cap", model.DayCap(1))
    whys = [client.post("/api/read", json={"facts": FACTS, "sample": 1}).json()["why"] for _ in range(2)]
    assert len(sent) == 1 and "used up" in whys[1]


@pytest.mark.parametrize("url, body, code", [
    ("/api/read", {"facts": FACTS, "text": "hello"}, 422),
    ("/api/read", {"facts": FACTS, "sample": 99}, 422),
    ("/api/read", {"facts": FACTS[:2], "text": OWN}, 409),
    ("/api/read", {"facts": FACTS, "text": "A: " + "x" * 30_000}, 422),
    ("/api/desk", {"features": [{"name": "x", "rule": "pets"}]}, 422),
    ("/api/desk", {"features": [{"name": "ad reporting", "rule": "emergency"}]}, 422),
    ("/api/desk", {"calls_day": 0}, 422),
    ("/api/desk", {"draft": {"facts": [{**FACTS[0], "says": []}, *FACTS[1:]]}}, 422),
    ("/api/release", {}, 409),
])
def test_wrong_input_gets_a_sentence(client, url, body, code):
    got = client.post(url, json=body)
    assert got.status_code == code and isinstance(got.json()["detail"], str)
    assert client.post(url, content="{").status_code == 422


@pytest.mark.parametrize("body, part", [
    ({"features": [{"name": f"f{i}", "rule": "emergency"} for i in range(7)]}, "at most 6 new features"),
    ({"features": [{"name": "x", "rule": "a" * 2001}]}, "300 characters"),
    ({"draft": {"facts": [{**FACTS[0], "says": []}, *FACTS[1:]]}}, "phrases that mean yes"),
    ({"draft": {"facts": [{**FACTS[0], "says": ["no"]}, *FACTS[1:]]}}, "3 to 60 characters"),
    ({"draft": {"facts": [{**FACTS[0], "question": ""}, *FACTS[1:]]}}, "5 to 300 characters"),
    ({"calls_day": "x"}, "Reset sample data"),
])
def test_wrong_input_is_told_in_plain_words(client, body, part):
    detail = client.post("/api/desk", json=body).json()["detail"]
    assert part in detail and "›" not in detail


def test_a_model_that_drips_is_given_up(client, monkeypatch):
    async def slow(*_):
        await asyncio.sleep(5)

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(model, "WAIT", 0.05)
    monkeypatch.setattr(model.httpx.AsyncClient, "post", slow)
    assert "did not answer" in client.post("/api/read", json={"facts": FACTS, "sample": 1}).json()["why"]


def test_too_much_is_refused(client):
    # Without a stated length too: the generator is sent in chunks.
    assert client.post("/api/desk", content=(b"x" * 100_000 for _ in range(11))).status_code == 413
    assert client.post("/api/desk", content=(c for c in (b"{", b"}")), headers={"content-type": "application/json"}).status_code == 200
    assert client.post("/api/desk", content="x" * 1_000_001).status_code == 413


def test_every_sample_call_is_labelled(client):
    assert len(calls()) == 24 and all(len(c.truth) == 7 for c in calls())
