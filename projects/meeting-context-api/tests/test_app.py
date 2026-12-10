from fastapi.testclient import TestClient

from meeting_context import evals, extract, redact, samples, transcript
from meeting_context.api import app

client = TestClient(app)
KEY = {"x-workspace-key": "test-workspace-key-0001"}
OTHER = {"x-workspace-key": "test-workspace-key-0002"}


def upload(**over):
    body = {"transcript": samples.STANDUP, "use_model": False, **over}
    return client.post("/v1/transcripts", json=body, headers=KEY)


def test_decisions_and_actions_cite_their_lines():
    d = upload().json()
    assert [x["line"] for x in d["decisions"]] == [6, 9, 11]
    assert [(x["line"], x["owner"], x["due"]) for x in d["action_items"]] == [(7, "Leo Park", "Thursday"), (8, "Priya Nair", "Friday"), (12, "Leo Park", "tomorrow")]


def test_suggestions_are_not_decisions():
    d = upload(transcript=samples.BRAINSTORM).json()
    assert d["decisions"] == [] and d["action_items"] == [] and d["open_questions"]


def test_redaction_happens_before_storage():
    d = upload(transcript=samples.CUSTOMER, redact_names=True, title="Call with Omar").json()
    stored = str(client.get(f"/v1/transcripts/{d['id']}", headers=KEY).json())
    for secret in ("Dana", "Ruiz", "Omar", "Haddad", "Nora", "omar@example.com", "555-0134"):
        assert secret not in stored
    assert "Speaker A" in stored and d["people_masked"] == 3


def test_lowercase_words_survive_redaction():
    assert redact.scrub("Grace asked for a grace period", {"Grace": "Speaker A"}) == "Speaker A asked for a grace period"


def test_same_upload_is_stored_once():
    first, second = upload(title="a").json(), upload(title="a").json()
    assert second["duplicate"] and first["id"] == second["id"]


def test_other_workspace_sees_nothing():
    d = upload().json()
    item = d["action_items"][0]["id"]
    assert client.get(f"/v1/transcripts/{d['id']}", headers=OTHER).status_code == 404
    assert client.get("/v1/action-items", headers=OTHER).json() == []
    assert client.patch(f"/v1/action-items/{item}", json={"status": "done"}, headers=OTHER).status_code == 404
    assert client.patch(f"/v1/action-items/{item}", json={"status": "done"}, headers=KEY).status_code == 200
    assert item in [x["id"] for x in client.get("/v1/action-items?status=done", headers=KEY).json()]


def test_missing_key_and_empty_input_are_refused():
    assert client.post("/v1/transcripts", json={"transcript": "A: hi"}).status_code == 422
    assert upload(transcript="   \n ").status_code == 422


def test_validator_rejects_unsupported_model_items():
    lines = transcript.parse(samples.STANDUP)
    kept, rejected = extract.validate({
        "decisions": [{"line": 99, "text": "Buy a factory"}, {"line": 3, "text": "Drop live streaming altogether"}, {"line": 6, "text": "Five minute batches, live streaming behind a setting"}],
        "action_items": [{"line": 7, "task": "Hire a lawyer", "owner": "Leo Park"}],
    }, lines)
    assert [k.line for k in kept] == [6]
    assert len(rejected) == 3


def test_model_garbage_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(extract.llm, "chat", lambda *a, **k: extract.llm.Reply("sorry, no", "free", "free model"))
    d = upload(use_model=True, title="garbage").json()
    assert "not valid JSON" in d["source"] and len(d["decisions"]) == 3


def test_model_never_sees_names_when_redacting(monkeypatch):
    seen = {}

    def fake(system, prompt, **k):
        seen["prompt"] = prompt
        return None

    monkeypatch.setattr(extract.llm, "chat", fake)
    upload(use_model=True, redact_names=True)
    assert not any(n in seen["prompt"] for n in ("Maya", "Leo", "Priya", "Chen", "Park", "Nair"))


def test_eval_gate():
    r = evals.report()
    assert r["gate"] == "pass", r["failures"]
    assert r["hard"]["errors"]


def test_pages_and_metrics():
    assert client.get("/health").json()["status"] == "ok"
    assert "Meeting context" in client.get("/").text
    assert client.get("/api/metrics").json()["requests"]
