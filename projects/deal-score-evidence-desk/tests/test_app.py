import pytest
from fastapi.testclient import TestClient

from dealdesk import backtest, crm, data, hygiene, reader, scoring
from dealdesk.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def deal(name="Halvorsen Freight"):
    rows = client.get("/api/forecast").json()["rows"]
    return client.get(f"/api/deals/{next(r['id'] for r in rows if r['account'] == name)}").json()


def test_fifty_stage_gated_checks():
    assert len(hygiene.CHECKS) == 50
    record = data.open_deals()["OPP-1001"]
    early = hygiene.run({**record, "stage": 1})
    assert early["due"] < hygiene.run({**record, "stage": 5})["due"] == 50


def test_seller_words_are_not_evidence():
    record = {"calls": [{"title": "c", "lines": [{"side": "seller", "who": "s", "text": "I own the budget."}]}]}
    assert reader.rules_read(record) == {}


def test_model_quote_must_be_verbatim_buyer_speech():
    record = data.open_deals()["OPP-1002"]
    real = reader.buyer_lines(record)[0]["text"]
    found, _ = reader.read(record, ask=lambda _: {"pain": real, "champion": "I will buy it all tomorrow."})
    assert list(found) == ["pain"]


def test_model_failure_falls_back_to_rules():
    def boom(_):
        raise TimeoutError

    record = data.open_deals()["OPP-1002"]
    found, by = reader.read(record, ask=boom)
    assert found == reader.rules_read(record) and "failed" in by


def test_commit_deal_at_risk_is_flagged_and_buyer_line_raises_score():
    before = deal()
    assert before["row"]["flag"] == "Commit at risk"
    after = client.post(f"/api/deals/{before['row']['id']}/calls",
                        json={"text": "I own the budget for this platform, so I approve it."}).json()
    assert after["row"]["score"] > before["row"]["score"]


def test_agent_cannot_change_amount():
    opp = deal()["row"]["id"]
    res = client.post(f"/api/deals/{opp}/try-write", json={"field": "Amount"})
    assert res.status_code == 403
    assert client.get("/api/audit").json()["entries"][0]["action"] == "write refused"
    with pytest.raises(crm.Refused):
        crm.Crm().write("a", opp, {"Deal_Score__c": 1, "StageName": "Won"})


def test_override_keeps_agent_score_and_needs_a_reason():
    before = deal()["row"]
    url = f"/api/deals/{before['id']}/override"
    assert client.post(url, json={"name": "Lee", "score": 70, "reason": "short"}).status_code == 422
    after = client.post(url, json={"name": "Lee", "score": 70, "reason": "Signer confirmed by phone"}).json()["row"]
    assert (after["score"], after["agent_score"], after["overridden"]) == (70, before["score"], True)


def test_gov_org_skipped_and_bad_record_does_not_stop_the_run():
    health = client.get("/api/forecast").json()["health"]
    assert [s["opp"] for s in health["skipped"]] == ["OPP-1010"]
    assert [e["opp"] for e in health["errors"]] == ["OPP-1011"]
    assert health["scored"] == 9


def test_audit_chain_detects_tampering():
    store = crm.Crm()
    store.write("a", "x", {"Deal_Score__c": 1})
    store.write("a", "x", {"Deal_Score__c": 2})
    assert store.verify()
    store.audit[0]["detail"] = {"Deal_Score__c": 99}
    assert not store.verify()


def test_backtest_holds_out_last_quarter_and_tuning_ignores_it():
    out = backtest.evaluate(scoring.WEIGHTS)
    assert out["held_out"]["deals"] == 60
    assert 0.6 < out["held_out"]["auc"] < 1
    chosen = backtest.tune()
    assert abs(sum(chosen.values()) - 1) < 1e-9


def test_weights_change_rescores():
    client.post("/api/weights", json={"hygiene": 0.7, "qualification": 0.1, "conversation": 0.1, "technical": 0.1})
    assert deal()["result"]["weights"]["hygiene"] == 0.7
