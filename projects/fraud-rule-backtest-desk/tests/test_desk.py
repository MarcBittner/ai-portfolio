import pytest
from fastapi.testclient import TestClient

from ruledesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def scenarios():
    return client.get("/api/scenarios").json()


def backtest(scenario, rule):
    return client.post("/api/backtest", json={"scenario": scenario, "rule": rule}).json()


def test_draft_rules_beat_live_rules():
    for s in scenarios():
        live, draft = s["live_result"], backtest(s["id"], s["draft"])["summary"]
        assert draft["recall"] > live["recall"] or draft["precision"] > live["precision"], s["id"]
        assert draft["recall"] == 1.0, s["id"]


def test_live_structuring_rule_catches_nothing_and_cannot_publish():
    s = scenarios()[0]
    assert s["live_result"]["caught"] == 0
    assert client.post("/api/rules", json={"scenario": s["id"], "rule": s["live"]}).status_code == 409
    assert client.post("/api/rules", json={"scenario": s["id"], "rule": s["draft"]}).json()[0]["mode"] == "shadow"


def test_cash_out_condition_removes_alerts():
    rule = scenarios()[0]["draft"]
    loose = backtest("structuring", rule)["summary"]
    strict = backtest("structuring", {**rule, "cashout_percent": 80, "cashout_hours": 120})["summary"]
    assert loose["false_positives"] > strict["false_positives"]
    assert strict["recall"] == 1.0


def test_case_recommends_cites_and_files_only_real_rows():
    s = scenarios()[0]
    alerts = backtest(s["id"], s["draft"])["alerts"]
    for a in alerts:
        case = client.post("/api/cases", json={"account_id": a["account_id"], "rule_name": "x" * 3}).json()
        assert case["recommendation"] == ("escalate" if a["label"] else "close"), a
    bad = next(a for a in alerts if a["label"])["account_id"]
    done = client.post(f"/api/cases/{bad}/decision", json={"decision": "escalate"}).json()
    own = {t["id"] for t in done["transactions"]}
    cited = {w for w in done["filing"].split() if w.startswith("TX-")}
    assert cited and cited <= own


def test_overruling_needs_a_note_and_empty_filing_is_refused():
    s = scenarios()[0]
    honest = next(a for a in backtest(s["id"], s["draft"])["alerts"] if not a["label"])["account_id"]
    client.post("/api/cases", json={"account_id": honest, "rule_name": "draft"})
    url = f"/api/cases/{honest}/decision"
    assert client.post(url, json={"decision": "escalate"}).status_code == 422
    assert client.post(url, json={"decision": "close"}).json()["status"] == "closed"


def test_rule_values_are_bound_not_spliced():
    rule = scenarios()[0]["draft"]
    assert client.post("/api/backtest", json={"scenario": "mule", "rule": {**rule, "kind": "x' OR 1"}}).status_code == 422
    out = backtest("structuring", rule)
    assert ":min_amount" in out["sql"] and str(rule["min_amount"]) not in out["sql"]
