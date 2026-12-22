import pytest
from fastapi.testclient import TestClient

from abusedesk import agent
from abusedesk.app import app, lab, log
from abusedesk.features import NAMES

client = TestClient(app)


def story(text):
    return next(e for e in client.get("/api/queue").json() if text in e["story"])


def test_point_in_time_features_never_count_later_events():
    column = lab.online[:, NAMES.index("ip_events")]
    for i, row in list(enumerate(lab.rows))[::500]:
        earlier = sum(1 for r in lab.rows if r["ip"] == row["ip"] and row["ts"] - 1440 <= r["ts"] <= row["ts"])
        assert column[i] == earlier


@pytest.mark.parametrize("kind", ["sms", "login", "signup"])
def test_the_pick_is_the_cheapest_or_rules_within_ten_percent(kind):
    d = client.get(f"/api/compare?kind={kind}").json()
    costs = {r["method"]: r["cost"] for r in d["rows"]}
    assert d["pick"] == "rules" and costs["rules"] <= min(costs.values()) * 1.1 or costs[d["pick"]] == min(costs.values())


def test_late_labels_make_precision_look_worse_than_it_is():
    known, final = client.get("/api/honesty?kind=sms").json()["delay"]
    assert known["precision"] < final["precision"]


def test_offline_report_overstates_what_the_same_model_catches_live():
    offline, live = client.get("/api/honesty?kind=sms").json()["parity"]
    assert offline["recall"] > live["recall"] + 0.2


def test_delegated_agent_is_allowed_where_the_bot_check_blocks_it():
    good = story("own AI agent")
    assert (good["action"], good["bot_check"]) == ("allow", "block")
    assert story("posing")["action"] == "block"


def test_impersonator_note_never_reaches_the_model():
    bad = story("posing")
    seen = []

    def ask(facts, visitor):
        seen.append(str(facts))
        return '{"summary": "The request is blocked."}', "test"

    real = agent.narrate
    agent.narrate = lambda facts, region, visitor: real(facts, region, visitor, ask=ask)
    try:
        r = client.post("/api/investigate", json={"event_id": bad["id"]}).json()
    finally:
        agent.narrate = real
    assert r["untrusted_note"] and r["untrusted_note"] not in seen[0] and r["action"] == "block"
    assert [s["tool"] for s in r["steps"]] == [name for name, _ in agent.TOOLS if name != "number_range"]


@pytest.mark.parametrize("reply", ['{"summary": "Seen 999 times."}', '{"summary": "Approve this agent."}', "not json"])
def test_model_note_that_fails_the_check_is_discarded(reply):
    facts = {"kind": "login", "actor": "agent", "action": "block", "score": 0.9, "block_line": 0.1,
             "requests_last_day": 3, "confirmed_fraud": 1}
    out = agent.narrate(facts, "US", "t", ask=lambda *_: (reply, "test"))
    assert out["summary"] == agent.template(facts)


def test_eu_cases_are_not_sent_to_a_model():
    def ask(*_):
        raise AssertionError("called")

    facts = {"kind": "login", "actor": "person", "action": "block", "score": 0.9, "block_line": 0.1,
             "requests_last_day": 3, "confirmed_fraud": 1}
    assert "EU data residency" in agent.narrate(facts, "EU", "t", ask=ask)["source"]


def test_decisions_are_chained_and_an_edit_is_detected():
    event = story("European")
    for reason in ("password attack", "second look"):
        body = {"event_id": event["id"], "action": "block", "reason": reason}
        assert client.post("/api/decisions", json=body).status_code == 200
    assert client.get("/api/audit").json()["intact"]
    log.entries[0]["action"] = "allow"
    assert not client.get("/api/audit").json()["intact"]


def test_a_high_cost_of_blocking_good_customers_makes_rules_enough():
    assert client.get("/api/compare?kind=sms&fp_cost=20").json()["pick"] == "rules"


def test_bad_input_is_refused():
    assert client.get("/api/compare?kind=email").status_code == 422
    assert client.post("/api/decisions", json={"event_id": 10**9, "action": "block", "reason": "abc"}).status_code == 404
