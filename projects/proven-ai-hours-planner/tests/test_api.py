import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient

from provenhours import main, note

from .facts import GOOD, facts


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(main, "calls", main.Budget())
    return TestClient(main.app)


def model(monkeypatch, handler):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(note, "transport", httpx.MockTransport(handler))


def reply(content):
    return lambda request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_without_a_model_the_plain_text_is_given_and_named(client):
    d = client.post("/api/note", json=facts()).json()
    assert d["source"] == "rules"
    assert "no model" in d["why"].lower()
    assert "38 hours" in d["text"]


def test_a_checked_model_draft_is_used(client, monkeypatch):
    model(monkeypatch, reply("```json\n" + json.dumps(GOOD) + "\n```"))
    d = client.post("/api/note", json=facts()).json()
    assert d["source"] == "model"
    assert "Summaries free 63 hours" in d["text"]


@pytest.mark.parametrize("content", ["Sure! Here is your note.", "[]", "null", json.dumps(GOOD | {"opening": "We saved 900 hours."})])
def test_a_draft_that_fails_the_check_is_replaced(client, monkeypatch, content):
    model(monkeypatch, reply(content))
    d = client.post("/api/note", json=facts()).json()
    assert d["source"] == "rules"
    assert "refused" in d["why"]
    assert "900" not in d["text"]


@pytest.mark.parametrize("answer", [httpx.Response(500), httpx.Response(200, text="<html>"), httpx.Response(200, json={"choices": []}),
                                    httpx.Response(200, json=[1])])
def test_a_broken_model_never_reaches_the_reader(client, monkeypatch, answer):
    model(monkeypatch, lambda request: answer)
    r = client.post("/api/note", json=facts())
    assert (r.status_code, r.json()["source"]) == (200, "rules")
    assert "did not answer" in r.json()["why"]


def test_a_slow_model_is_given_up(client, monkeypatch):
    async def slow(request):
        await asyncio.sleep(5)

    monkeypatch.setattr(note, "TIMEOUT", 0.05)
    model(monkeypatch, slow)
    assert client.post("/api/note", json=facts()).json()["source"] == "rules"


def test_model_calls_are_capped(client, monkeypatch):
    model(monkeypatch, reply(json.dumps(GOOD)))
    monkeypatch.setattr(main, "calls", main.Budget(per_day=1))
    assert client.post("/api/note", json=facts()).json()["source"] == "model"
    d = client.post("/api/note", json=facts()).json()
    assert d["source"] == "rules" and "limit" in d["why"]


def test_wrong_and_oversized_bodies_are_refused(client):
    assert client.post("/api/note", json={}).status_code == 422
    assert client.post("/api/note", json=facts(claimed="many")).status_code == 422
    assert client.post("/api/note", content=b"x" * 200_000).status_code == 413
    assert client.post("/api/note", content=iter([b"x"])).status_code == 411


def test_the_largest_tables_the_page_accepts_still_get_a_note(client):
    # 20,000 lines of 9,999,999 items and 1,000,000 minutes are within the limits of the page.
    big = 3 * 10**15
    assert client.post("/api/note", json=facts(claimed=big, holds=-big, low=-big, high=big)).status_code == 200


def test_a_wrong_address_shows_a_page_with_a_way_back():
    # The build copies web/public as it is, so this needs no built page.
    public = Path(__file__).parents[1] / "web" / "public"
    r = TestClient(StaticFiles(directory=public, html=True)).get("/nowhere")
    assert r.status_code == 404
    assert 'href="/"' in r.text


def test_a_missing_file_is_not_cached(client):
    r = client.get("/assets/old.js")
    assert (r.status_code, r.headers["cache-control"]) == (404, "no-cache")


def test_the_page_is_not_cached_and_unknown_paths_are_404(client, tmp_path):
    assert client.get("/api/none").status_code == 404
    if main.WEB.is_dir():
        assert client.get("/").headers["cache-control"] == "no-cache"
