import json

import pytest
from fastapi.testclient import TestClient

from playback_triage import api, llm


@pytest.fixture
def client():
    return TestClient(api.create_app())


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_flow(client):
    assert client.get("/api/incidents").json()["incidents"] == []
    s = client.post("/api/load-sample").json()["stats"]
    assert s["stored"] == 6000
    incs = client.get("/api/incidents").json()["incidents"]
    assert [i["id"] for i in incs] == ["INC-1", "INC-2", "INC-3"]
    again = client.post("/api/load-sample").json()
    assert again["added"] == 0


def test_ingest_duplicate_dropped(client):
    e = {"id": "a1", "ts": 1, "platform": "ios", "sdk": "4.1.0", "edge": "iad-1", "rendition": "480p",
         "codec": "h264", "customer": "social-app", "ttff_ms": 500, "rebuffer_ms": 10, "error": None}
    assert client.post("/api/events", json={"events": [e]}).json()["added"] == 1
    assert client.post("/api/events", json={"events": [e]}).json()["duplicates"] == 1


def test_batch_cap(client):
    assert client.post("/api/events", json={"events": [{}] * 501}).status_code == 422


def test_note_offline_is_labelled(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/load-sample")
    out = client.post("/api/incidents/INC-1/note").json()["model"]
    assert out["tier"] == "offline" and out["text"] == ""
    assert client.post("/api/incidents/INC-9/note").status_code == 404


def test_note_off_topic_dropped(client, monkeypatch):
    monkeypatch.setattr(llm, "draft_note", lambda f, v="": {"tier": "fallback", "label": "small model", "text": "Hello there."})
    client.post("/api/load-sample")
    out = client.post("/api/incidents/INC-1/note").json()["model"]
    assert out["text"] == "" and "did not use the evidence" in out["label"]


def test_note_on_topic_shown(client, monkeypatch):
    txt = "The android sdk 2.3.0 playback sessions show slow first frame; check the prefetch setting."
    monkeypatch.setattr(llm, "draft_note", lambda f, v="": {"tier": "fallback", "label": "small model", "text": txt})
    client.post("/api/load-sample")
    assert client.post("/api/incidents/INC-1/note").json()["model"]["text"] == txt


def test_gateway_response_parsed(monkeypatch):
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"x_tier": "fallback", "x_label": "L", "choices": [{"message": {"content": " hi "}}]}).encode()
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: R())
    assert llm.draft_note("f") == {"tier": "fallback", "label": "L", "text": "hi"}
