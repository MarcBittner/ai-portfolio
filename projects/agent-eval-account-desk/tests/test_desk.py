import pytest
from fastapi.testclient import TestClient

from evaldesk import evals
from evaldesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset():
    client.post("/api/reset")


def test_portfolio_ranks_the_falling_account_first():
    accounts = client.get("/api/portfolio").json()["accounts"]
    assert [a["id"] for a in accounts] == ["harbor", "cedar", "meridian", "lattice"]
    assert [a["band"] for a in accounts] == ["At risk", "Watch", "Healthy", "Healthy"]
    assert accounts[0]["risk"] == 100


def test_signals_come_from_sql():
    signals = {s["key"]: s for s in client.get("/api/accounts/harbor").json()["signals"]}
    assert signals["trace_change"]["value"] == "-48%"
    assert signals["eval_coverage"]["value"] == "10%"
    assert "SELECT" in signals["teams_active"]["sql"]


@pytest.mark.parametrize("account,before,after,total",
                         [("harbor", 2, 6, 6), ("cedar", 2, 5, 6), ("meridian", 2, 4, 4), ("lattice", 2, 4, 4)])
def test_new_prompt_is_compared_on_the_same_traces(account, before, after, total):
    result = client.post(f"/api/accounts/{account}/compare").json()
    assert (result["before"]["passed"], result["after"]["passed"], result["after"]["total"]) == (before, after, total)
    assert result["newly_failing"] == []


def test_invented_number_fails_grounding():
    passed, reason = evals.grounded({"answer": "You have 120 days.", "context": "You have 60 days."})
    assert not passed and "120" in reason


def test_qbr_needs_evidence_then_cites_it():
    first = client.get("/api/accounts/harbor/qbr").json()
    assert not first["ready"]
    client.post("/api/accounts/harbor/compare")
    second = client.get("/api/accounts/harbor/qbr").json()
    assert second["ready"] and "from 2 to 6 passing" in second["evidence"]
    assert any("Fraud ML" in step for step in second["plan"])


def test_reset_drops_the_proof():
    client.post("/api/accounts/cedar/compare")
    client.post("/api/reset")
    assert not client.get("/api/accounts/cedar/qbr").json()["ready"]


def test_unknown_account_and_page():
    assert client.get("/api/accounts/nope").status_code == 404
    assert "Agent eval account desk" in client.get("/").text
