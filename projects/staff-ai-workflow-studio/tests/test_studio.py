import pytest
from fastapi.testclient import TestClient

from studio import engine, llm
from studio.api import app
from studio.data import CONCERNS, SAMPLE_NOTES, WORKFLOWS

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def modes(wid, approved=False):
    return {s["id"]: s["mode"] for s in engine.redesign(wid, approved)["steps"]}


def test_sensitive_and_judgment_steps_stay_with_people():
    for w in WORKFLOWS:
        for s in engine.redesign(w["id"], True)["steps"]:
            if s["judgment"] or s["data"] == "sensitive":
                assert s["mode"] == "person"


def test_donor_data_needs_an_approved_platform():
    assert modes("grant-report")["gifts"] == "person"
    assert modes("grant-report", True)["gifts"] == "template"


def test_redaction_removes_name_email_and_phone():
    out = engine.redact(SAMPLE_NOTES)
    assert not out["blocked"]
    for secret in ("Noa", "Levin", "example.edu", "014-2290"):
        assert secret not in out["text"]


def test_sensitive_note_is_never_sent(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: pytest.fail("sent"))
    r = client.post("/api/draft", json={"notes": SAMPLE_NOTES + " Said the anxiety is bad."}).json()
    assert r["blocked"] == ["anxiety"] and r["draft"] == "" and r["text"] == ""


def test_model_sees_only_masked_notes(monkeypatch):
    seen = []

    def fake(system, prompt, *a, **k):
        seen.append(prompt)
        return {"text": "Hi [student], you can write me at a@b.org", "tier": "free", "label": "free"}

    monkeypatch.setattr(llm, "chat", fake)
    r = client.post("/api/draft", json={"notes": SAMPLE_NOTES}).json()
    assert "Noa" not in seen[0] and "[email]" in r["draft"]


@pytest.mark.parametrize("bad", ["Don't worry, you will be fine.", "I promise no one will lose a job, you have my word."])
def test_weak_model_reply_is_replaced(monkeypatch, bad):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": bad, "tier": "free", "label": "free"})
    r = client.post("/api/concern", json={"workflow": "coffee-follow-up", "concern": CONCERNS[2]}).json()
    assert r["rejected"] and r["reply"] != bad and all(c["ok"] for c in r["checks"])


def test_fallback_reply_passes_every_check_for_every_workflow():
    for w in WORKFLOWS:
        assert all(c["ok"] for c in engine.check_reply(engine.plain_reply(engine.redesign(w["id"]))))


def test_pages_and_errors():
    assert client.get("/health").json()["status"] == "ok"
    assert "Redesign a team" in client.get("/").text
    assert client.post("/api/redesign", json={"workflow": "nope"}).status_code == 404
    assert "## Steps" in client.post("/api/redesign", json={"workflow": "survey-themes"}).json()["playbook"]


def test_a_note_said_again_is_not_passed_off_as_a_draft(monkeypatch):
    echo = "Coffee with [student]. Enjoyed cooking, inquired about the dinner team."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": echo, "tier": "free", "label": "free"})
    r = client.post("/api/draft", json={"notes": SAMPLE_NOTES}).json()
    assert r["draft"].startswith("Hi [student]") and "failed a check" in r["source"]


def test_a_draft_with_an_invented_price_is_replaced(monkeypatch):
    made_up = "Hi [student], the spring trip costs you $50."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": made_up, "tier": "free", "label": "free"})
    r = client.post("/api/draft", json={"notes": SAMPLE_NOTES}).json()
    assert "$50" not in r["draft"] and "failed a check" in r["source"]
