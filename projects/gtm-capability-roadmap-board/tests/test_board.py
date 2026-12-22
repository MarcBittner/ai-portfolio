import pytest
from fastapi.testclient import TestClient

from gtmboard import ai, data, rules
from gtmboard.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def test_capacity_is_never_exceeded_without_a_pin():
    for cap in (13, 34, 80):
        rows = rules.roadmap(data.requests(), cap, {})
        assert all(points <= cap for points in rules.used(rows).values())


def test_sox_work_is_placed_first():
    rows = rules.roadmap(data.requests(), 34, {})
    assert rows[0]["sox"]


def test_pin_needs_a_reason_and_shows_what_moved():
    assert client.post("/api/requests/R07/pin", json={"quarter": "Q1", "reason": " "}).status_code == 422
    body = client.post("/api/requests/R07/pin", json={"quarter": "Q1", "reason": "CRO request"}).json()
    assert any(line.startswith("R07") for line in body["moved"]) and len(body["moved"]) > 1
    assert "Placed by GTM: CRO request" in client.get("/api/brief").text


def test_release_needs_approval_passing_uat_independent_tester_and_training():
    assert client.post("/api/requests/R01/release").status_code == 409
    spec = client.post("/api/requests/R01/draft").json()["specs"]["R01"]
    assert spec["source"].startswith("Standard template")
    early = {"tester": "Sales", "results": ["pass"] * 3, "trained": True}
    assert client.post("/api/requests/R01/uat", json=early).status_code == 409
    client.post("/api/requests/R01/approve", json={"criteria": spec["criteria"]})
    for change, expected in [({"results": ["pass", "fail", "pass"]}, "failed UAT"),
                             ({"tester": "Finance"}, "SOX"), ({"trained": False}, "Training")]:
        client.post("/api/requests/R01/uat", json={**early, **change})
        assert expected in client.post("/api/requests/R01/release").json()["detail"]
    client.post("/api/requests/R01/uat", json=early)
    assert client.post("/api/requests/R01/release").json()["specs"]["R01"]["released"]


def test_vague_criteria_are_refused():
    client.post("/api/requests/R02/draft")
    assert client.post("/api/requests/R02/approve", json={"criteria": ["It works well"]}).status_code == 422


def test_model_draft_is_used_only_when_it_has_the_shape():
    r = data.requests()[0]
    good = "\n".join(f"- Given case {i}, when saved, then kept." for i in range(3))
    assert ai.draft(r, chat=lambda s, p: (good, "model"))["source"] == "model"
    assert ai.draft(r, chat=lambda s, p: ("Sure, here you go", "model"))["source"].startswith("Standard")
