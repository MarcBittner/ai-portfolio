import io
import zipfile

from fastapi.testclient import TestClient

from assist import llm
from assist.api import app

client = TestClient(app)


def test_pages_and_extension_download():
    assert "Support reply writing assistant" in client.get("/").text
    assert client.get("/health").json()["status"] == "ok"
    z = zipfile.ZipFile(io.BytesIO(client.get("/extension.zip").content))
    assert {n.split("/")[1] for n in z.namelist()} == {"assist.js", "content.js", "manifest.json"}


def test_accepting_a_suggestion_shows_on_the_dashboard_once():
    before = client.get("/v1/stats").json()
    edit = client.post("/v1/edits", json={"text": "i will recieve it", "surface": "extension"}).json()["edits"][0]
    assert client.post("/v1/feedback", json={"id": edit["id"], "accepted": True}).status_code == 200
    assert client.post("/v1/feedback", json={"id": edit["id"], "accepted": True}).status_code == 404
    after = client.get("/v1/stats").json()
    assert after["accepted"] == before["accepted"] + 1
    assert after["by_surface"]["extension"] >= 1 and after["latency"]["edits"]["p50_ms"] is not None


def test_model_only_sees_redacted_text(monkeypatch):
    seen = {}

    def fake(system, prompt, *a, **k):
        seen["prompt"] = prompt
        return {"text": '[{"original":"you where","replacement":"you were","reason":"grammar"}]', "tier": "t", "model": "m", "label": "l"}

    monkeypatch.setattr(llm, "chat", fake)
    out = client.post("/v1/model-edits", json={"text": "bo@example.com you where charged"}).json()
    assert "bo@example.com" not in seen["prompt"]
    assert out["edits"][0]["start"] == len("bo@example.com ")


def test_no_model_is_said_plainly(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.post("/v1/model-edits", json={"text": "hello"}).json()["available"] is False


def test_bad_model_answer_only_lets_the_grammar_fix_through():
    d = client.get("/api/bad-model-answer").json()
    assert [a["original"] for a in d["accepted"]] == ["you where"] and len(d["rejected"]) == 4


def test_long_input_is_refused():
    assert client.post("/v1/edits", json={"text": "a" * 2001}).status_code == 422
