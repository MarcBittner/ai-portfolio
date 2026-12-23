import json

import pytest
from fastapi.testclient import TestClient

from jlsync import api, note

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def person(name):
    return next(p for p in client.get("/api/state").json()["people"] if p["name"] == name)


def findings():
    return client.get("/api/state").json()["findings"]


def test_new_hire_gets_role_accounts_and_a_compliant_mac():
    r = client.post("/api/hr/hire").json()
    assert r["signature"] == "verified" and all(s["ok"] for s in r["steps"])
    dana = person("Dana Reyes")
    assert dana["apps"]["jira"]["groups"] == ["eng-projects", "jira-software"]
    assert dana["mac"]["filevault"] and dana["mac"]["macos"] == "15.2"


def test_leaver_is_cut_at_the_identity_provider_first():
    r = client.post("/api/hr/leave").json()
    assert r["steps"][0]["system"] == "google"
    marcus = person("Marcus Lee")
    assert not any(a["active"] or a["groups"] for a in marcus["apps"].values())
    assert marcus["mac"]["locked"]


def test_role_change_removes_old_access():
    client.post("/api/hr/move")
    assert person("Ana Costa")["apps"]["slack"]["groups"] == ["eng", "general"]


def test_repeated_event_sends_nothing():
    client.post("/api/hr/hire")
    again = client.post("/api/hr/hire").json()
    assert again["duplicate"] and again["steps"] == []


def test_bad_signature_changes_nothing():
    assert client.post("/api/hr/leave?forged=true").status_code == 401
    body = json.dumps({"type": "employee.terminated", "employee_id": "E104", "name": "Tom Becker", "department": "Engineering"})
    assert client.post("/webhooks/hris", content=body, headers={"x-signature": "é".encode("latin-1")}).status_code == 401
    assert person("Tom Becker")["status"] == "active"
    assert client.post("/webhooks/hris", content=body, headers={"x-signature": api.sign(body.encode())}).status_code == 200


def test_outage_leaves_jira_for_retry_and_finishes_the_rest():
    client.post("/api/faults", json={"jira_down": True})
    r = client.post("/api/hr/leave").json()
    assert {s["system"] for s in r["steps"] if not s["ok"]} == {"jira"}
    assert "Not finished: Jira" in r["note"]["text"]
    assert person("Marcus Lee")["apps"]["jira"]["active"]
    assert any(f["who"] == "Marcus Lee" for f in findings())
    client.post("/api/faults", json={})
    left = client.post("/api/retry/E102").json()["steps"]
    assert {s["system"] for s in left} == {"jira"} and all(s["ok"] for s in left)


def test_rate_limit_is_retried():
    client.post("/api/faults", json={"slack_rate_limit": True})
    slack = [s for s in client.post("/api/hr/hire").json()["steps"] if s["system"] == "slack"]
    assert slack[0]["tries"] == 2 and all(s["ok"] for s in slack)


def test_review_finds_seeded_problems_and_fixes_close_them():
    found = findings()
    assert {f["control"] for f in found} == {"CC6.1", "CC6.2", "CC6.3", "CC7.1"}
    assert len(found) == 5
    for f in found:
        assert client.post("/api/review/fix", json={"who": f["who"], "what": f["what"]}).json()["ok"]
    assert findings() == []
    assert client.post("/api/review/fix", json={"who": found[0]["who"], "what": found[0]["what"]}).status_code == 409
    assert "Review fix" in client.get("/api/evidence.csv").text


def test_scim_list():
    assert client.get("/scim/slack/v2/Users").json()["totalResults"] == 6


def test_model_note_must_name_the_failed_system():
    steps = [{"ok": False, "label": "Jira"}]
    bad = note.write("Marcus Lee", "Offboarding", steps, chat=lambda p, v: ("Marcus is all done.", "m"))
    assert "left out the failure" in bad["source"]
    good = note.write("Marcus Lee", "Offboarding", steps, chat=lambda p, v: ("Marcus: Jira is not finished.", "m"))
    assert good["source"].startswith("Written by m")
