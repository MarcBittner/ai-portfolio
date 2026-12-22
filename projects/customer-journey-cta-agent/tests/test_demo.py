import pytest
from fastapi.testclient import TestClient

from journeycta import llm
from journeycta.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def run(account):
    return client.post(f"/api/accounts/{account}/run").json()


def approve(cta, outage=False):
    return client.post(f"/api/ctas/{cta['id']}/approve", json={"simulate_salesforce_outage": outage}).json()


def test_unmatched_records_are_quarantined_and_resync_adds_nothing():
    before = client.get("/api/overview").json()
    assert [q["record_id"] for q in before["quarantine"]] == ["CS-5005"]
    after = client.post("/api/sync").json()
    assert [s["loaded"] for s in after["sources"]] == [s["loaded"] for s in before["sources"]]
    assert len(after["quarantine"]) == 1


@pytest.mark.parametrize("account,kind", [("001-101", "Risk"), ("001-102", "Onboarding"), ("001-103", "Renewal"),
                                          ("001-105", "Expansion")])
def test_each_journey_gets_its_cta(account, kind):
    cta = run(account)["cta"]
    assert cta["type"] == kind
    assert cta["evidence"] and all(i in cta["summary"] for i in cta["evidence"])
    assert "@" not in cta["summary"]


def test_healthy_account_gets_no_cta():
    result = run("001-106")
    assert result["cta"] is None and result["blocked"] is None


def test_planner_reads_only_what_it_needs():
    assert "onboarding.plan" in [s["tool"] for s in run("001-102")["steps"]]
    assert "training.completions" not in [s["tool"] for s in run("001-106")["steps"]]


def test_stale_data_holds_the_agent_until_resync():
    held = run("001-104")
    assert "days old" in held["blocked"] and "cta" not in held
    client.post("/api/accounts/001-104/resync-gainsight")
    client.post("/api/sync")
    assert run("001-104")["cta"]["type"] == "Adoption"
    assert len([a for a in client.get("/api/overview").json()["accounts"] if a["stale"]]) == 0


def test_retry_after_partial_failure_sends_each_target_once():
    cta = run("001-101")["cta"]
    first = approve(cta, outage=True)
    assert first["status"] == "partly sent" and list(first["delivered"]) == ["gainsight"]
    second = approve(cta)
    assert second["status"] == "sent" and set(second["delivered"]) == {"gainsight", "salesforce"}
    assert approve(cta)["delivered"] == second["delivered"]
    assert run("001-101")["cta"]["id"] == cta["id"]
    assert len(client.get("/api/overview").json()["ctas"]) == 1


def test_dismissed_cta_cannot_be_sent():
    cta = run("001-103")["cta"]
    assert client.post(f"/api/ctas/{cta['id']}/dismiss", json={"reason": "Already in talks"}).status_code == 200
    assert client.post(f"/api/ctas/{cta['id']}/approve", json={}).status_code == 409


@pytest.mark.parametrize("text", ["Call ann@x.example today.", "Health fell 99 points.", ""])
def test_bad_model_text_falls_back_to_template(monkeypatch, text):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(llm, "gateway", lambda prompt: text)
    summary, by = llm.summarize("Health fell 28 points.", ["GS-101"])
    assert summary.startswith("Health fell 28 points.") and by.startswith("Template")
