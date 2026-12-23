import pytest
from fastapi.testclient import TestClient

from submission_agent import agent, api

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    api.reset()


def get(sid):
    return client.get(f"/api/submissions/{sid}").json()


def approve(sid, role):
    return client.post(f"/api/submissions/{sid}/approve", json={"role": role})


def test_recommendations():
    assert [get(f"S-10{i}")["recommendation"] for i in range(1, 5)] == ["quote", "refer", "decline", "need information"]


def test_every_supported_value_has_its_source_line():
    result = get("S-101")
    for field in result["fields"].values():
        assert field["quote"] in result["documents"][field["source"]]


def test_injection_and_personal_data_never_reach_the_documents_sent_to_the_model():
    result = get("S-103")
    text = " ".join(result["documents"].values())
    assert result["flagged"] and "Ignore all previous" not in text
    assert "219-09-9999" not in text and "84-1234567" not in text


def test_a_value_its_quote_does_not_state_is_unsupported():
    docs = {"a": "Annual revenue: $5"}
    assert agent.verify("revenue", {"value": "500", "quote": "Annual revenue: $5"}, docs)[0] == "unsupported"
    assert agent.verify("revenue", {"value": "5", "quote": "not there"}, docs)[0] == "unsupported"


def test_authority_to_write():
    assert approve("S-101", "assistant").status_code == 403
    assert approve("S-102", "underwriter").status_code == 403
    assert approve("S-102", "senior underwriter").json()["written"]["status"] == "quote with referral approval"
    first = approve("S-101", "underwriter").json()["written"]
    assert approve("S-101", "underwriter").json()["written"] == first


def test_missing_value_blocks_until_corrected_and_becomes_an_eval_case():
    assert approve("S-104", "underwriter").status_code == 409
    fixed = client.post("/api/submissions/S-104/corrections", json={"field": "revenue", "value": "$1.8M"}).json()
    assert fixed["recommendation"] == "quote" and fixed["fields"]["revenue"]["value"] == "1800000"
    report = client.post("/api/evals", json={"version": "v2"}).json()
    assert {"case": "S-104", "field": "Annual revenue", "expected": "1800000", "got": None} in report["live"]["misses"]


def test_bad_correction_is_rejected():
    assert client.post("/api/submissions/S-104/corrections",
                       json={"field": "revenue", "value": "lots"}).status_code == 422


def test_release_gate_blocks_the_weaker_prompt():
    report = client.post("/api/evals", json={"version": "v1"}).json()
    assert report["failures"] and report["candidate"]["accuracy"] < report["live"]["accuracy"]
    assert client.post("/api/release", json={"version": "v1"}).status_code == 409
    assert client.post("/api/release", json={"version": "v2"}).status_code == 200


def test_audit_chain_detects_an_edit():
    get("S-101")
    approve("S-101", "underwriter")
    assert client.get("/api/audit").json()["intact"]
    api.STATE["audit"][0]["detail"] = "changed"
    assert not client.get("/api/audit").json()["intact"]
