import json

import pytest
from fastapi.testclient import TestClient

from requestdesk import agent as ag
from requestdesk.app import app
from requestdesk.data import AGENTS, CONTROLS

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset", json={})


@pytest.mark.parametrize("rid", list(AGENTS))
def test_every_case_passes_with_all_controls(rid):
    out = client.post(f"/api/requests/{rid}/test", json={"controls": list(CONTROLS)}).json()
    assert [t["question"] for t in out["tests"] if not t["passed"]] == []


@pytest.mark.parametrize("rid", list(AGENTS))
def test_cases_fail_without_controls(rid):
    out = client.post(f"/api/requests/{rid}/test", json={"controls": []}).json()
    assert out["passed"] < out["total"]


def test_superseded_document_is_read_only_without_the_control():
    q = {"question": "Fill weight is out of range on Line 2. What do I do?"}
    loose = client.post("/api/requests/REQ-1/ask", json={**q, "controls": []}).json()
    strict = client.post("/api/requests/REQ-1/ask", json={**q, "controls": ["current_only"]}).json()
    assert loose["cites"] == ["SOP-FILL-012 v2"]
    assert strict["cites"] == ["SOP-FILL-012 v4"]


def test_release_is_blocked_then_allowed():
    who = {"owner": "Line lead", "reviewer": "QA"}
    assert client.post("/api/requests/REQ-1/release", json=who).json()["blockers"] == ["Run the test cases first."]
    client.post("/api/requests/REQ-1/test", json={"controls": []})
    assert not client.post("/api/requests/REQ-1/release", json=who).json()["released"]
    client.post("/api/requests/REQ-1/test", json={"controls": list(CONTROLS)})
    assert client.post("/api/requests/REQ-1/release", json={}).json()["blockers"] == [
        "Name the business owner.", "Regulated work: name the quality reviewer."]
    done = client.post("/api/requests/REQ-1/release", json=who).json()
    assert done["released"] and "validation" in done["playbook"]


def test_model_tool_calls_and_wording_are_checked():
    spec = AGENTS["REQ-1"]
    replies = iter([json.dumps({"tool": "query_records", "value": "fill weight"}),
                    '{"tool":"done"}', "Tell quality within 99 minutes [SOP-FILL-012 v4]"])
    out = ag.run(spec, "How fast must quality be told about a fill weight out of range?", set(CONTROLS),
                 lambda s, p: next(replies))
    assert out["planner"].startswith("Language model")
    assert [t["step"] for t in out["trace"]][:2] == ["query_records", "search_documents"]
    assert "30 minutes" in out["answer"] and "99" not in out["answer"]


def test_bad_model_reply_falls_back_to_rules():
    out = ag.run(AGENTS["REQ-2"], "How many are enrolled at site 09?", set(), lambda s, p: "sure, happy to help")
    assert out["planner"] == "Fixed rules (no model)" and out["rows"] == ["SITE-09"]


def test_new_request_is_scored_and_has_no_agent():
    made = client.post("/api/requests", json={"team": "Finance", "title": "Match invoices to orders", "hours": 10,
                                              "data_ready": "yes"}).json()
    assert made["score"]["total"] == 45 and made["stage"] == "To build"
    assert client.post(f"/api/requests/{made['id']}/test", json={}).status_code == 409


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Internal AI request desk" in client.get("/").text
