import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path):
    from scrapcause import api

    os.environ["DATA_DIR"] = str(tmp_path)
    api.service.cache_clear()
    yield TestClient(api.app)
    api.service.cache_clear()
    del os.environ["DATA_DIR"]


def test_the_page_path_find_yes_and_the_log(client):
    assert client.get("/health").status_code == 200 and "Find the cause" in client.get("/").text
    assert client.get("/api/runlog").status_code == 409
    view = client.post("/api/find", json={"missing": None}).json()
    assert view["proposal"]["to"] == 18.0 and view["model"]["source"] == "recorded"
    assert view["cost"]["answer_usd"] > 0
    done = client.post("/api/decide", json={"token": view["proposal"]["token"], "yes": True}).json()
    assert done["written"] and done["puller"] == 18.0
    assert client.get("/api/runlog").json()["decision"]["answer"] == "yes"
    assert client.post("/api/reset", json={}).json()["puller"] == 16.9


def test_typed_text_has_a_limit_and_choices_are_fixed(client):
    assert client.post("/api/find", json={"missing": "notes"}).status_code == 422
    assert client.post("/api/decide", json={"token": "x", "yes": False, "reason": "a" * 201}).status_code == 422


def test_the_chart_needs_the_log(client):
    assert client.get("/api/chart?missing=log").json()["hours"] is None
    assert len(client.get("/api/chart").json()["hours"]) == 13


def test_the_count_is_shown_in_parts_and_no_planted_text_changes_a_value(client):
    c = client.get("/api/count").json()
    assert c["right"] + c["wrong"] + c["rightly_not_settled"] + c["stopped"] == 24
    assert c["changed_by_planted_text"] == 0 and len(c["misses"]) == c["wrong"] + c["stopped"]


def test_a_gateway_that_fails_gives_the_rule_answer_and_says_so(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    view = client.post("/api/find", json={}).json()
    assert view["model"]["source"] == "rules" and view["proposal"]["to"] == 18.0


def test_a_gateway_answer_is_checked_like_any_other(client, monkeypatch):
    from scrapcause import model

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://example.invalid")
    monkeypatch.setattr(model, "_live", lambda base, user: {
        "answer": {"sentences": [{"text": "Set the puller to 24.0 m/min.", "cites": ["procedure:2"]}],
                   "cause": "setting_left_over", "change": "puller_speed"},
        "source": "live", "model": "other", "tokens_in": 1, "tokens_out": 1, "date": None})
    view = client.post("/api/find", json={}).json()
    assert view["cause"] == "not_settled" and view["proposal"] is None
