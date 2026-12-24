import http.client
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from test_letter import FACTS
from test_notes import CAT, EN

from promisedesk import gateway
from promisedesk.main import app

client = TestClient(app)
BODY = {"text": EN, "asOf": "2027-01-04", "catalogue": CAT}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    gateway.recent.clear()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_works_without_a_model_and_says_so():
    r = client.post("/api/read-notes", json=BODY).json()
    assert r["source"] == "rules" and "No model is connected" in r["note"]
    assert client.post("/api/letter", json=FACTS).json()["source"] == "rules"


def test_a_dead_gateway_is_not_a_server_error(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/read-notes", json=BODY)
    assert r.status_code == 200 and r.json()["source"] == "rules"


@pytest.mark.parametrize("change", [{"text": ""}, {"text": "x" * 8001}, {"asOf": "soon"}, {"catalogue": {}}])
def test_wrong_input_is_refused(change):
    assert client.post("/api/read-notes", json=BODY | change).status_code == 422


def test_model_calls_are_capped(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(gateway, "time", SimpleNamespace(monotonic=lambda: 100.0))
    for _ in range(gateway.PER_MINUTE):
        client.post("/api/letter", json=FACTS)
    assert "busy" in client.post("/api/letter", json=FACTS).json()["note"]


def test_the_gateway_is_called_the_openai_way(monkeypatch):
    seen = {}

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return json.dumps({"model": "m-1", "choices": [{"message": {"content": "hi"}}]}).encode()

    def fake(req, timeout):
        seen.update(url=req.full_url, body=json.loads(req.data))
        return Reply()

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw/")
    monkeypatch.setattr(gateway.urllib.request, "urlopen", fake)
    assert gateway.chat("s", "p") == ("hi", "m-1")
    assert seen["url"] == "http://gw/v1/chat/completions" and [m["role"] for m in seen["body"]["messages"]] == ["system", "user"]


@pytest.mark.parametrize("base", ["http://gw", "http://gw/v1", "http://gw/v1/"])
def test_the_address_may_end_in_v1(monkeypatch, base):
    seen = []
    monkeypatch.setenv("LLM_GATEWAY_URL", base)
    monkeypatch.setattr(gateway.urllib.request, "urlopen", lambda req, timeout: seen.append(req.full_url) or (_ for _ in ()).throw(OSError()))
    client.post("/api/letter", json=FACTS)
    assert seen == ["http://gw/v1/chat/completions"]


@pytest.mark.parametrize("fault", [http.client.BadStatusLine("x"), http.client.IncompleteRead(b"")])
def test_a_garbled_gateway_reply_falls_back(monkeypatch, fault):
    def garbled(req, timeout):
        raise fault

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(gateway.urllib.request, "urlopen", garbled)
    assert client.post("/api/letter", json=FACTS).json()["source"] == "rules"
