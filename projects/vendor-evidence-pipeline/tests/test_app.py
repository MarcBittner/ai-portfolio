import pytest
from fastapi.testclient import TestClient

from vendorpipe import api, assess, corpus, evals, gateway, parse

ocr = pytest.mark.skipif(not parse.ocr_available(), reason="tesseract not installed")


@pytest.fixture
def client():
    api._sessions.clear()
    c = TestClient(api.app)
    c.headers["x-session"] = "test-session-0001"
    return c


def findings(client, **body):
    r = client.post("/api/assess", json=body)
    assert r.status_code == 200, r.text
    return {f["id"]: f for f in r.json()["findings"]}


def test_broken_file_dead_letters_after_three_attempts_then_redrives(client):
    s = client.post("/api/ingest", json={}).json()
    assert [d["file"] for d in s["dead"] if d["file"] == corpus.BROKEN] == [corpus.BROKEN]
    assert [e["attempt"] for e in s["log"] if e["file"] == corpus.BROKEN] == [1, 2, 3]
    assert findings(client)["restore"]["status"] == "no_evidence"
    s = client.post("/api/redrive").json()
    assert corpus.BROKEN not in [d["file"] for d in s["dead"]]
    assert findings(client)["restore"]["status"] == "met"
    assert client.post("/api/redrive").status_code == (409 if not s["dead"] else 200)


def test_duplicate_delivery_is_skipped_and_adds_no_chunks(client):
    once = client.post("/api/ingest", json={}).json()["chunks"]
    client.post("/api/reset")
    s = client.post("/api/ingest", json={"deliver_twice": True}).json()
    assert [e for e in s["log"] if e["result"] == "skipped duplicate"]
    assert s["chunks"] == once


@ocr
def test_golden_set_end_to_end_with_ocr(client):
    client.post("/api/ingest", json={})
    client.post("/api/redrive")
    got = findings(client)
    assert {k: v["status"] for k, v in got.items()} == corpus.GOLDEN
    assert got["pentest"]["source"].startswith("pentest-letter-scan.pdf")


def test_fallback_cache_spend_and_budget(client):
    client.post("/api/ingest", json={})
    first = findings(client, throttled=["bedrock"])
    assert first["mfa"]["provider"] == "OpenAI"
    assert [a["provider"] for a in first["mfa"]["attempts"]] == ["bedrock", "openai"]
    assert first["mfa"]["cost"] > 0
    again = findings(client)
    assert again["mfa"]["cached"] and again["mfa"]["cost"] == 0
    client.post("/api/reset")
    client.post("/api/ingest", json={})
    tight = findings(client, budget=0.001)
    assert tight["restore"]["status"] == "not_run"
    assert client.get("/api/state").json()["spend"] <= 0.001


def test_every_provider_throttled_is_reported_not_crashed(client):
    client.post("/api/ingest", json={})
    got = findings(client, throttled=list(gateway.PROVIDERS))
    assert {f["status"] for f in got.values()} == {"not_run"}


def test_structured_reply_must_match_schema_and_quote_the_evidence():
    chunks = [{"doc": "a.pdf", "where": "page 1", "text": "Customer data is encrypted at rest with AES-256."}]
    assert assess.validate('{"status":"met","quote":"Customer data is encrypted at rest"}', chunks)[1]
    with pytest.raises(ValueError):
        assess.validate('{"status":"met","quote":"Keys are rotated every week"}', chunks)
    with pytest.raises(ValueError):
        assess.validate('{"status":"fine"}', chunks)


def test_real_model_route(client, monkeypatch):
    client.post("/api/ingest", json={})
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(gateway, "real_model", lambda *a: '{"status":"met","quote":"made up words entirely"}')
    r = client.post("/api/findings/encrypt/real-model").json()
    assert r["accepted"] is False

    def boom(*a):
        raise TimeoutError

    monkeypatch.setattr(gateway, "real_model", boom)
    assert client.post("/api/findings/encrypt/real-model").status_code == 424


@ocr
@pytest.mark.parametrize("name,ship", [("current", True), ("no-ocr", False), ("tiny-chunks", False)])
def test_eval_gate(name, ship):
    assert evals.gate(name)["ship"] is ship


def test_upload_is_parsed_and_bounded(client):
    assert client.put("/api/files/note.txt", content=b"Customer data is encrypted at rest.").status_code == 200
    assert client.put("/api/files/evil.exe", content=b"x").status_code == 422
    assert client.put("/api/files/big.txt", content=b"x" * 1_000_001).status_code == 413
    assert client.post("/api/assess", json={}).status_code == 409
