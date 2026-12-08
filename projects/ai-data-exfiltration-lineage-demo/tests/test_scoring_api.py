import pytest
from fastapi.testclient import TestClient

from exfil_lineage import narrate, scoring
from exfil_lineage.api import app

client = TestClient(app)


def test_score_numbers_are_pinned():
    s = scoring.run()
    assert (s["cases"], s["risky"], s["look_alikes"]) == (16, 13, 3)
    assert s["lineage"]["precision"] == 1.0 and s["lineage"]["fn"] == 1
    assert s["lineage"]["recall"] == pytest.approx(12 / 13, abs=1e-3)
    assert s["baseline"]["fp"] == 3 and s["baseline"]["recall"] < 0.5
    assert len(s["out_of_scope"]) == 2


def test_decoys_not_reported():
    rows = {r["id"]: r for r in scoring.run()["rows"]}
    assert all(rows[i]["lineage"] == "allow" for i in ("d01", "d02", "d03"))


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "Data lineage" in client.get("/").text


def test_evaluate_case_and_custom():
    r = client.post("/api/evaluate", json={"case_id": "r05"}).json()
    assert r["decision"] == "block" and r["baseline"]["decision"] == "block"
    custom = {"source": "crm-export", "hops": ["copy"], "destination": "chat-consumer",
              "content": "just a summary", "device_group": "byod-unmanaged"}
    assert client.post("/api/evaluate", json={"custom": custom}).json()["decision"] == "out_of_scope"
    custom["device_group"] = "pilot-macos"
    assert client.post("/api/evaluate", json={"custom": custom}).json()["decision"] == "block"


@pytest.mark.parametrize("body", [
    {}, {"case_id": "nope"}, {"case_id": "r01", "mode": "x"},
    {"custom": {"destination": "nope"}},
    {"custom": {"destination": "ent-llm", "source": "nope"}},
    {"custom": {"destination": "ent-llm", "hops": ["teleport"]}},
])
def test_bad_requests(body):
    assert client.post("/api/evaluate", json=body).status_code in (404, 422)


def test_narrate_validator():
    assert narrate.valid("Blocked at the endpoint because customer data was leaving.", "block")
    assert not narrate.valid("We allowed it.", "block")
    assert not narrate.valid("Blocked, though it could be allowed.", "block")
    assert not narrate.valid("Nothing to see.", "block")


def test_narrate_without_gateway_is_labelled_template(monkeypatch):
    monkeypatch.setattr(narrate, "GATEWAY", "")
    r = client.post("/api/narrate", json={"case_id": "r01"}).json()
    assert r["source"] == "template" and "no model gateway" in r["label"]


def test_narrate_rejects_bad_model_output(monkeypatch):
    monkeypatch.setattr(narrate, "GATEWAY", "http://x")
    monkeypatch.setattr(narrate, "_ask", lambda p, v: {
        "choices": [{"message": {"content": "Allowed, no problem."}}], "x_tier": "fallback"})
    r = client.post("/api/narrate", json={"case_id": "r01"}).json()
    assert r["source"] == "template" and "rejected" in r["label"]


def test_narrate_accepts_good_model_and_labels_tier(monkeypatch):
    monkeypatch.setattr(narrate, "GATEWAY", "http://x")
    monkeypatch.setattr(narrate, "_ask", lambda p, v: {
        "choices": [{"message": {"content": "Blocked: customer data was heading to a chat site."}}],
        "x_tier": "fallback", "x_label": "small CPU model", "model": "qwen"})
    r = client.post("/api/narrate", json={"case_id": "r01"}).json()
    assert r["source"] == "model" and "fallback" in r["label"] and "small CPU model" in r["label"]


def test_narrate_offline_tier_is_template(monkeypatch):
    monkeypatch.setattr(narrate, "GATEWAY", "http://x")
    monkeypatch.setattr(narrate, "_ask", lambda p, v: {
        "choices": [{"message": {"content": "Blocked."}}], "x_tier": "offline"})
    r = client.post("/api/narrate", json={"case_id": "r01"}).json()
    assert r["source"] == "template" and "offline" in r["label"]


def test_narrate_busy_gateway_retries_then_labels(monkeypatch):
    import io
    import urllib.error

    calls = []

    def busy(p, v):
        calls.append(1)
        raise urllib.error.HTTPError(
            "u", 429, "busy", {}, io.BytesIO(b'{"error":{"limit":"busy","retry_after":0}}')
        )

    monkeypatch.setattr(narrate, "GATEWAY", "http://x")
    monkeypatch.setattr(narrate, "_ask", busy)
    r = client.post("/api/narrate", json={"case_id": "r01"}).json()
    assert len(calls) == 2 and "busy" in r["label"] and r["source"] == "template"
