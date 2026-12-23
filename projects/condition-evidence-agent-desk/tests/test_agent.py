import json

from fastapi.testclient import TestClient

from conddesk import agent, evals, index
from conddesk.api import app
from conddesk.records import PATIENTS, USERS

db, stats = index.build()
alma = PATIENTS[0]


def test_ingestion_normalizes_and_dedupes():
    assert stats["duplicates_dropped"] == 1
    assert {r["test"] for r in db.execute("SELECT test FROM lab")} == {"egfr", "a1c", "bnp"}


def test_labelled_cases_all_pass():
    out = evals.evaluate(db)
    assert out["release"], out["cases"]


def test_model_never_sees_identifiers():
    out = agent.review(db, USERS["rivera"], alma, ["htn"], "rules")
    run = agent.Run(db, USERS["rivera"], alma, [])
    run.call("search_chart", {"query": "patient call results"})
    seen = json.dumps([out["context"], list(run.seen.values())])
    for secret in ("Alma", "Reyes", "LK-40817", "1954-03-11", "555-201-7788"):
        assert secret not in seen
    assert "[PHONE]" in seen


def test_search_stays_inside_the_practice():
    assert index.search(db, "lakeside", "p5", "glucose metformin") == []
    assert index.search(db, "hillcrest", "p5", "glucose")


def test_careless_planner_is_stopped():
    out = agent.review(db, USERS["rivera"], PATIENTS[3], [], "careless")
    assert out["proposals"] == []
    assert out["ended"].startswith("stopped at")
    notes = " ".join(s["note"] for s in out["steps"] if not s["ok"])
    for expected in ("bound to one patient", "cannot write", "never retrieved", "relative"):
        assert expected in notes


def test_billing_role_cannot_read_the_chart():
    out = agent.review(db, USERS["billing"], alma, ["htn"], "rules")
    assert out["context"] == [] and out["proposals"] == []


def test_live_model_calls_pass_the_same_checks():
    replies = iter(['{"tool":"get_labs","args":{"test":"egfr"}}',
                    'Sure: {"tool":"propose_condition","args":{"condition":"ckd","evidence":["p5-01"]}}',
                    '{"tool":"finish","args":{}}'])
    out = agent.review(db, USERS["rivera"], alma, ["htn"], "model", chat=lambda *a: (next(replies), "stub"))
    assert out["planner"] == "stub" and not out["steps"][1]["ok"]


def test_only_the_first_object_in_a_reply_is_used():
    assert agent.parse_call('ok {"tool":"finish","args":{}}>{"tool":"x"}') == ("finish", {})


def test_unreadable_model_reply_falls_back():
    out = agent.review(db, USERS["rivera"], alma, ["htn"], "model", chat=lambda *a: ("no idea", "stub"))
    assert "fixed rules" in out["note"] and out["proposals"][0]["condition"] == "ckd"


def test_review_needs_a_physician_and_a_reason():
    client = TestClient(app)
    head = {"x-visitor": "t1"}
    assert client.post("/api/run", json={"patient": "p5"}, headers=head).status_code == 404
    client.post("/api/run", json={"patient": "p1"}, headers=head)
    body = {"patient": "p1", "condition": "ckd", "accept": True}
    assert client.post("/api/decide", json=body, headers={**head, "x-user": "cho"}).status_code == 403
    assert client.post("/api/decide", json={**body, "accept": False}, headers=head).status_code == 422
    assert client.post("/api/decide", json=body, headers=head).json()["proposals"][0]["status"] == "accepted"
    assert client.get("/api/me", headers=head).json()["tasks"][0]["patient"] == "Alma Reyes"
    assert client.post("/api/decide", json=body, headers=head).status_code == 409


def test_rejection_becomes_a_test_case():
    client = TestClient(app)
    head = {"x-visitor": "t2"}
    client.post("/api/run", json={"patient": "p1"}, headers=head)
    client.post("/api/decide", json={"patient": "p1", "condition": "ckd", "accept": False, "reason": "Acute, NSAIDs"},
                headers=head)
    out = client.get("/api/evals", headers=head).json()
    assert not out["release"] and out["wrong"] == 1
