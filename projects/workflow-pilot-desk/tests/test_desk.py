import io
import json

import pytest
from fastapi.testclient import TestClient

from pilotdesk import prototypes, score
from pilotdesk.app import app

client = TestClient(app)


@pytest.mark.parametrize(("key", "version", "call"), [
    ("leads", "first", "Rework"), ("leads", "team", "Ship"),
    ("quotes", "first", "Rework"), ("quotes", "team", "Ship"),
    ("credits", "first", "Not worth automating"), ("credits", "team", "Not worth automating"),
])
def test_calls_at_default_threshold(key, version, call):
    assert score.replay(key, version, 0.7)["call"] == call


def test_work_not_done_is_not_billed():
    assert prototypes.quote_lines("Replaced filter. Did not replace capacitor.", "team")[0] == ["filter"]
    assert "capacitor" in prototypes.quote_lines("Replaced filter. Did not replace capacitor.", "first")[0]


def test_low_threshold_lets_an_unsure_answer_through():
    assert score.replay("leads", "team", 0.3)["handled"] > score.replay("leads", "team", 0.7)["handled"]


def test_rollout_needs_a_passing_test():
    assert client.get("/api/workflows/leads/rollout?version=first").status_code == 409
    body = client.get("/api/workflows/leads/rollout?version=team").json()
    assert [t["stalled"] for t in body["teams"]] == [False, True]
    assert body["measured"] < body["planned"]
    assert "After-hours answering" in body["board_note"]


def test_api_edges():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.get("/api/workflows/none").status_code == 404
    assert client.get("/api/workflows/leads?threshold=2").status_code == 422
    assert client.get("/api/workflows/leads?version=model").status_code == 409


@pytest.mark.parametrize(("content", "expected"), [
    ({"answer": ["nurture"], "confidence": 0.8}, ("nurture", 0.8)),
    ({"answer": ["call_police"], "confidence": 1}, ("book_today", 0.0)),
    ("not json", ("book_today", 0.0)),
])
def test_model_reply_is_checked(monkeypatch, content, expected):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid/v1")
    text = content if isinstance(content, str) else json.dumps(content)
    reply = json.dumps({"choices": [{"message": {"content": text}}]}).encode()

    def opener(request, timeout):
        return io.BytesIO(reply)

    assert prototypes.model_answer("Route.", "hi", ["book_today", "nurture"], False, opener) == expected
