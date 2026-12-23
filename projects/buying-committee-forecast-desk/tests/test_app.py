from fastapi.testclient import TestClient

from committee_desk import data, engine
from committee_desk.app import app

client = TestClient(app)


def desk(touches=None):
    res = client.post("/api/desk", json={"touches": touches or {}})
    assert res.status_code == 200
    return res.json()


def deal(body, account_id):
    return next(d for d in body["deals"] if d["id"] == account_id)


def touch(person, shows, day="2026-03-16"):
    return {"date": day, "person": person, "kind": "meeting", "shows": [shows] if shows else []}


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Buying committee forecast desk" in client.get("/").text


def test_rep_commit_is_not_backed_by_evidence():
    body = desk()
    assert body["summary"]["rep_commit"] == 730_000
    assert body["summary"]["evidence_commit"] == 0
    north = deal(body, "northwind")
    assert north["evidence_stage"] == "validation"
    assert north["overstated"] and north["single_threaded"]
    assert deal(body, "harbor")["evidence_stage"] == "business_case"


def test_sponsor_and_budget_move_the_stage():
    north = deal(desk({"northwind": [touch("p4", "budget")]}), "northwind")
    assert north["evidence_stage"] == "business_case"
    assert north["coverage"]["exec"]["state"] == "engaged"
    assert not north["single_threaded"]


def test_security_and_paper_turn_harbor_into_commit():
    body = desk({"harbor": [touch("p2", "security"), touch("p4", "paper")]})
    assert deal(body, "harbor")["evidence_stage"] == "commit"
    assert body["summary"]["evidence_commit"] == 265_000


def test_old_activity_goes_stale():
    cobalt = deal(desk(), "cobalt")
    assert cobalt["coverage"]["exec"]["state"] == "stale"
    assert cobalt["evidence_stage"] == "discovery"


def test_drafts_only_quote_a_real_signal():
    for account in data.ACCOUNTS:
        for move in engine.assess(account)["moves"]:
            if move["draft"]:
                assert move["draft"]["cites"] in account["signals"]
                assert move["draft"]["cites"]["text"] in move["draft"]["body"]
            else:
                assert move["note"].startswith("No draft")


def test_governance_questions_follow_the_gaps():
    topics = lambda s: [q["topic"] for q in engine.governance_questions(s)]
    cobalt = data.ACCOUNTS[2]["systems"][0]
    assert topics(cobalt) == ["Bias", "Auditability", "Model risk", "Personal data"]
    clean = {**cobalt, "eval_set": True, "decision_log": True, "owner": "x", "personal_data": False}
    assert topics(clean) == []


def test_prospects_ranked_by_signals():
    ranked = client.get("/api/prospects").json()
    assert [p["name"] for p in ranked] == ["Ridgeline Bank", "Aster Learning", "Solstice Energy"]
    assert ranked[0]["opener"]["body"].startswith("I saw this")


def test_bad_input_is_refused():
    post = lambda t: client.post("/api/desk", json={"touches": t}).status_code
    assert post({"nobody": []}) == 404
    assert post({"northwind": [touch("p9", None)]}) == 422
    assert post({"northwind": [touch("p1", None, "2027-01-01")]}) == 422
    assert post({"northwind": [touch("p1", "vibes")]}) == 422
