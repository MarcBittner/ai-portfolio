from __future__ import annotations

import re

from fastapi.testclient import TestClient

from channelhub.api import app


def test_health_returns_200_through_the_lifespan(stack):
    with TestClient(app) as c:
        r = c.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_first_response_is_small(client):
    r = client.get("/")
    assert r.status_code == 200
    assert len(r.content) < 20_000


def test_about_states_where_ai_is_used_and_labels_data_synthetic(client):
    about = client.get("/api/about").json()
    assert "invented" in about["synthetic"]
    assert "tested code" in about["ai"]
    assert about["company"] == "Zentail"


def test_no_banned_words_in_api_text(client):
    text = client.get("/api/about").text + client.get("/api/channels").text
    assert not re.search(r"fallback|qwen|small model|unsplash", text, re.I)
