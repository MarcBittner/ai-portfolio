from fastapi.testclient import TestClient

from lessonstudio import engine, llm
from lessonstudio.api import app
from lessonstudio.data import WORKFLOWS

client = TestClient(app)


def samples(workflow):
    return {c["id"]: {"output": c["sample"], "source": "hand-written sample"} for c in WORKFLOWS[workflow]["cases"]}


def test_invented_date_and_false_refund_fail_their_checks():
    failed = [c["name"] for r in engine.score("meeting-actions", {"no-date": "Priya - doc - June 15"}) for c in r["checks"] if not c["ok"]]
    assert failed == ["says 'no date' instead of guessing", "adds no number that is not in the notes"]
    refund = engine.score("support-reply", {"late-refund": "We will refund you within 14 days."})[0]
    assert not refund["ok"]


def test_numbered_lists_are_not_invented_numbers():
    ok, _ = engine.run_check({"kind": "numbers_from_input"}, "Sam will call.", "1. Sam - call\n2. no date")
    assert ok


def test_lesson_carries_the_failures_and_the_real_scope():
    d = client.post("/api/package", json={"workflow": "plain-summary", "tool": "X", "entries": samples("plain-summary")}).json()
    assert "Tested X on 2 of 2 inputs" in d["scope"]
    assert "does not inflate the feature" in d["lesson"].split("## Where it broke")[1]


def test_draft_checker_flags_hype_and_passes_the_generated_item():
    body = {"workflow": "plain-summary", "entries": samples("plain-summary")}
    item = client.post("/api/package", json=body).json()["newsletter"]
    flagged = client.post("/api/check-draft", json={**body, "draft": "It never fails and saves 5 hours."}).json()["sentences"][0]["flags"]
    assert len(flagged) == 3
    scope_line = [s for s in client.post("/api/check-draft", json={**body, "draft": item}).json()["sentences"] if s["sentence"].startswith("Tested")]
    assert scope_line and not scope_line[0]["flags"]


def test_nothing_tested_means_no_lesson():
    assert client.post("/api/package", json={"workflow": "plain-summary", "entries": {}}).status_code == 422


def test_live_run_without_a_model_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/run", json={"workflow": "plain-summary", "case_id": "export"})
    assert r.status_code == 503 and "sample" in r.json()["detail"]
    assert llm.gateway_url() == ""
