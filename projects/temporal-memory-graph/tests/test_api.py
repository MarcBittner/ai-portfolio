import pytest
from fastapi.testclient import TestClient

from memgraph import db, samples
from memgraph.api import app

TODAY = "2026-12-15"


@pytest.fixture()
def client():
    with TestClient(app) as c:
        db.reset()
        yield c


def ask(client, question, as_of=TODAY, known_by=TODAY):
    r = client.post("/api/ask", json={"question": question, "as_of": as_of, "known_by": known_by})
    assert r.status_code == 200
    return r.json()


def test_alias_and_current_value_beat_the_most_similar_note(client):
    r = ask(client, samples.QUESTIONS[0])
    assert "Anna lives in Denver" in r["answer"]
    assert "Boston" in r["vector_only"]["body"] and r["vector_only"]["stale"]


def test_as_of_returns_what_was_true_then(client):
    assert "Boston" in ask(client, samples.QUESTIONS[0], as_of="2026-09-01")["answer"]
    assert "in draft" in ask(client, "What is the status of the Q4 roadmap?", as_of="2026-09-01")["answer"]
    assert "approved" in ask(client, "What is the status of the Q4 roadmap?")["answer"]


def test_two_hops(client):
    assert "Priya is Head of Product" in ask(client, samples.QUESTIONS[1])["answer"]
    assert "billing migration is on track" in ask(client, samples.QUESTIONS[3])["answer"]


def test_late_correction_changes_the_past_only_once_it_is_known(client):
    q = "Who owns the Q4 roadmap?"
    assert "Marco" in ask(client, q, as_of="2026-10-15", known_by="2026-11-01")["answer"]
    assert "Priya" in ask(client, q, as_of="2026-10-15")["answer"]
    assert "Marco" in ask(client, q, as_of="2026-09-15")["answer"]


def test_failures_say_which_step_stopped(client):
    r = ask(client, "Where does Marco live?")
    assert r["answer"] is None and "No note says" in r["why_not"]
    assert [s["tool"] for s in r["trace"] if not s["ok"]] == ["walk_graph", "answer"]
    early = ask(client, "Where does my sister live?", as_of="2026-01-01")
    assert "held on 2026-01-01" in early["why_not"]
    assert ask(client, "Where does my sister live?", known_by="2026-01-01")["answer"] is None
    assert ask(client, "Tell me about Anna")["why_not"].startswith("The planner")


def test_new_note_closes_the_old_fact_and_replay_adds_nothing(client):
    note = {"body": "Anna moved to Seattle.", "said_on": TODAY}
    first = client.post("/api/notes", json=note).json()
    assert [f["object"] for f in first["added"]] == ["Seattle"]
    assert [f["object"] for f in first["closed"]] == ["Denver"]
    again = client.post("/api/notes", json=note).json()
    assert again["duplicate"] and again["added"] == []
    assert "Seattle" in ask(client, samples.QUESTIONS[0])["answer"]


def test_multi_valued_relations_accumulate_until_ended(client):
    def on(who):
        return ask(client, f"What is {who} working on?")

    client.post("/api/notes", json={"body": "Dana joined the billing migration.", "said_on": TODAY})
    assert len(on("Dana")["path"]) == 2
    client.post("/api/notes", json={"body": "Lee rolled off the Android beta.", "said_on": TODAY})
    assert on("Lee")["answer"] is None


def test_model_outage_still_stores_the_note(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/notes", json={"body": "Anna settled in Seattle.", "said_on": TODAY, "use_model": True}).json()
    assert r["model"] == "no model is configured" and r["added"] == []


def test_page_and_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Temporal memory graph" in client.get("/").text
