import time

import pytest
from fastapi.testclient import TestClient

from drill import fix, play
from drill.main import app
from tests.test_play import HOLD, LAUNCH, flow

client = TestClient(app)


def test_health():
    assert client.get("/health").status_code == 200


def test_the_first_screen_names_the_two_amounts():
    r = client.post("/api/check", json={"text": LAUNCH, "faults": 2})
    assert r.headers["cache-control"] == "private, no-store"
    body = r.json()
    assert (len(body["failures"]), body["states"]) == (11, 561)
    top = body["failures"][0]
    assert top["title"] == "Budget works with 1,500 points, Offers with 1,750 points"
    assert [e["fault"] for e in top["events"]].count(True) == top["faults"] == 1
    assert {r["team"] for r in top["rest"] if r["bad"]} == {"Offers", "Delivery"}


def test_solve_returns_the_new_text_and_a_reason_for_each_change():
    body = client.post("/api/solve", json={"text": LAUNCH, "faults": 2}).json()
    assert body["left"] == 0 and all(c["why"] and c["drill"] and c["proof"] for c in body["changes"])
    assert client.post("/api/check", json={"text": body["text"], "faults": 3}).json()["failures"] == []


@pytest.mark.parametrize("text, says", [
    ("", "Start with the lines"),
    ("steps: [", "is not valid YAML"),
    ("a: &a [1]\nb: *a", "anchors and aliases"),
    ("[" * 20_000, "nested too deeply"),
    ("steps: []", "at least one step"),
    ("steps:\n  - id: a", "has no team"),
    (flow(HOLD, HOLD), "Two steps are called hold"),
    (flow(HOLD + ", uses: model"), "not an earlier decision step"),
    (flow(HOLD + ", needs: [hold]"), "not another step"),
    (flow(HOLD + ", idempotency_key: maybe"), "is yes or no"),
    (flow(HOLD + ", retries: 3"), "no setting called retries"),
    (flow(*[HOLD.replace("hold,", f"h{i},") for i in range(9)]), "up to 8 steps"),
    (flow("id: d, team: M, call: x, decision: [a]"), "No step makes anything"),
])
def test_unusable_files_get_a_sentence(text, says):
    r = client.post("/api/check", json={"text": text})
    assert r.status_code == 422 and says in r.json()["detail"] and r.json()["detail"].endswith(".")


def test_limits():
    assert client.post("/api/check", json={"text": "x" * 120_000}).status_code == 413
    assert client.post("/api/check", json={"text": LAUNCH, "faults": 9}).status_code == 422
    assert client.post("/api/solve", json={"text": LAUNCH, "failure": {"rule": "none", "step": "x"}}).json()["changes"] == []


def test_the_largest_workflow_is_played_or_refused_in_time(monkeypatch):
    monkeypatch.setattr(fix, "MAX_SECONDS", 2.0)
    monkeypatch.setattr(play, "MAX_SECONDS", 2.0)
    steps = [HOLD.replace("hold,", f"s{i},") + ", cancel: c, cancel_by: amount" for i in range(8)]
    began = time.thread_time()
    for path in ("check", "solve"):
        r = client.post(f"/api/{path}", json={"text": flow(*steps), "faults": 3})
        assert r.status_code == 200 or "Allow fewer faults" in r.json()["detail"]
    assert time.thread_time() - began < 12
