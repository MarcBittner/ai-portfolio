import json

import pytest

from board import allocation, standards

pytestmark = pytest.mark.django_db


def post(client, path, data):
    return client.post(path, json.dumps(data), content_type="application/json")


def test_board_and_health(client):
    assert client.get("/health").json()["ok"]
    data = client.get("/api/board").json()
    assert data["forecast"]["on_track"] == 3 and data["standards"]["blocked"] == 2


def test_record_and_reset_a_decision(client):
    plan = allocation.default_plan()
    assert post(client, "/api/decisions", {"plan": plan, "reason": " "}).status_code == 400
    made = post(client, "/api/decisions", {"plan": plan, "reason": "claims needs a reviewer"})
    assert made.status_code == 201 and made.json()["decisions"][0]["on_track"] == 3
    assert post(client, "/api/reset", {}).json() == {"decisions": []}


def test_a_proposed_change_is_checked(client):
    change = {**standards.CHANGES[0], "model_access": "direct"}
    assert post(client, "/api/changes", {"change": change}).json()["findings"][0]["control"].startswith("NYDFS")
    assert post(client, "/api/changes", {"change": {"money": "x"}}).status_code == 400


def test_junk_bodies_are_refused(client):
    for path in ("/api/forecast", "/api/note", "/api/changes", "/api/decisions"):
        assert client.post(path, "[[[", content_type="application/json").status_code == 400
