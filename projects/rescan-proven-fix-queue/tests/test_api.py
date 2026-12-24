import csv
import io

import pytest
from fastapi.testclient import TestClient

from fixqueue import ai
from fixqueue.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def queue():
    return client.get("/api/queue").json()


def evidence():
    return {r["finding"]: r for r in csv.DictReader(io.StringIO(client.get("/api/evidence.csv").text))}


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "rescan" in client.get("/").text.lower()


def test_the_guided_path():
    q = queue()
    first = next(f for f in q["findings"] if f["id"] == q["start"])
    fid = first["id"]
    assert first["ticket_done"] and first["severity"] == "critical" and len(first["tools"]) == 3
    failed = client.post(f"/api/findings/{fid}/rescan").json()
    assert failed["passed"] is False and failed["finding"]["due"] == first["due"]
    refused = client.post(f"/api/findings/{fid}/accept",
                          json={"approver": "Head of Security", "control": "Access logs are reviewed daily", "days": 30})
    assert refused.status_code == 409
    note = client.post(f"/api/findings/{fid}/note").json()
    assert note["source"] == "Rule-based template" and first["due"] in note["text"]
    assert client.post(f"/api/findings/{fid}/followup").json()["passed"] is True
    row = evidence()[fid]
    assert row["closed_by_rescan"] == "yes" and row["within_sla"] == "yes" and row["reopened"] == "1"


def test_every_open_finding_can_be_fixed_and_proven():
    for f in queue()["findings"]:
        assert client.post(f"/api/findings/{f['id']}/followup").json()["passed"], f["id"]


def test_reset_restores_the_data():
    before = queue()
    client.post(f"/api/findings/{before['start']}/followup")
    client.post("/api/reset")
    assert queue() == before


def test_typed_text_cannot_become_a_spreadsheet_formula():
    target = next(f for f in queue()["findings"] if f["severity"] == "high" and f["status"] != "closed")
    ok = client.post(f"/api/findings/{target['id']}/accept",
                     json={"approver": "Head of Security", "control": "=HYPERLINK(1) reviewed daily by team",
                           "days": 30})
    assert ok.status_code == 200
    assert evidence()[target["id"]]["compensating_control"].startswith("'=")


def test_unknown_finding_is_404():
    assert client.post("/api/findings/nope/rescan").status_code == 404


FACTS = {"resource": "exports-bucket", "severity": "critical", "due": "2030-03-17", "owner": "Data team",
         "title": "Bucket is public", "evidence": "Block Public Access is off", "account": "111122223333"}
GOOD = "Data team: exports-bucket is still public. It is critical and due 2030-03-17. Please turn on the block."


def test_the_model_never_sees_the_account_id_and_a_good_draft_is_used():
    seen = []

    def chat(system, prompt, visitor):
        seen.append(system + prompt)
        return GOOD, "test model"

    note = ai.note(FACTS, chat=chat)
    assert note["source"] == "test model" and "111122223333" not in seen[0]


@pytest.mark.parametrize("bad", [
    GOOD.replace("2030-03-17", "next month"),
    GOOD.replace("critical", "low"),
    GOOD.replace("exports-bucket", "the bucket"),
    GOOD + " The issue has been fixed.",
    GOOD + " Account 999900001111.",
    GOOD + " Escalation is on 2031-01-01.",
])
def test_a_wrong_draft_is_replaced_by_the_rule_based_note(bad):
    note = ai.note(FACTS, chat=lambda *a: (bad, "test model"))
    assert note["source"] == "Rule-based template" and note["checked"].startswith("Model draft")


def test_a_model_that_is_down_falls_back():
    def chat(*a):
        raise OSError("timed out")

    assert ai.note(FACTS, chat=chat)["checked"] == "Model unavailable"
