import pytest
from fastapi.testclient import TestClient

from sitedesk.api import app

client = TestClient(app)


def as_(role):
    return {"X-Role": role}


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def train(only=None):
    return client.post("/api/model/train", json={"only": only}).json()


def test_post_training_on_all_reviews_passes_and_only_an_approver_promotes():
    assert train()["passed"]
    assert client.post("/api/model/promote", headers=as_("scientist")).status_code == 403
    assert client.post("/api/model/promote", headers=as_("approver")).json() == {"live": "v2"}


def test_one_engine_reviews_are_blocked_because_another_engine_regresses():
    c = train("pocket")
    assert not c["passed"] and "Nucleic acids" in c["reason"]
    assert client.post("/api/model/promote", headers=as_("approver")).status_code == 409


def test_vendor_support_sees_receipts_but_never_results():
    assert client.get("/api/jobs/JOB-101/results", headers=as_("vendor")).status_code == 403
    receipts = client.get("/api/overview").json()["receipts"]
    assert receipts and "CAND-" not in str(receipts) and "score" not in str(receipts)


def test_a_review_is_kept_and_counted():
    before = client.get("/api/overview").json()["reviews"]
    client.post("/api/jobs/JOB-101/review", json={"candidate": "CAND-101-01", "accepted": False})
    assert client.get("/api/overview").json()["reviews"] == before + 1


def test_an_edited_audit_record_is_detected():
    client.post("/api/jobs/run-next")
    assert client.get("/api/audit/verify").json()["intact"]
    client.post("/api/audit/tamper")
    assert client.get("/api/audit/verify").json() == {"intact": False, "broken_at": 1, "entries": 2}


def test_queue_runs_out_cleanly():
    codes = [client.post("/api/jobs/run-next").status_code for _ in range(6)]
    assert codes == [200] * 5 + [409]


def test_page_serves():
    assert "Partner-site model desk" in client.get("/").text
