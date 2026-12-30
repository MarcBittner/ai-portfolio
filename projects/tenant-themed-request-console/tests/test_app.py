import pytest
from fastapi.testclient import TestClient

from themed_requests.app import app

SESSION = "test-session-1"
client = TestClient(app)


def head(role, session=SESSION):
    return {"x-role": role, "x-session": session}


def call(role, interaction, body, tenant="harbor", session=SESSION):
    return client.post(f"/api/{tenant}/interactions/{interaction}", json=body,
                       headers=head(role, session))


def seen(role, tenant="harbor", session=SESSION):
    return client.get(f"/api/{tenant}/requests", headers=head(role, session)).json()


ASK = {"medicine": "sample-biologic", "reason": "allergy", "note": "private note"}


@pytest.fixture(autouse=True)
def fresh():
    from themed_requests.app import store
    store.sessions.clear()


def test_request_waits_then_staff_decides_and_member_sees_it():
    first = call("member", "exception.request", ASK).json()
    assert first["status"] == "pending"
    assert seen("member")[0]["status"] == "pending"
    done = call("staff", "exception.decide",
                {"request_id": first["request_id"], "decision": "approve"})
    assert done.status_code == 200
    assert seen("member")[0]["status"] == "approved"
    again = call("staff", "exception.decide",
                 {"request_id": first["request_id"], "decision": "approve"})
    assert again.status_code == 409


@pytest.mark.parametrize("role", ["member", "partner"])
def test_only_staff_may_decide(role):
    rid = call("member", "exception.request", ASK).json()["request_id"]
    r = call(role, "exception.decide", {"request_id": rid, "decision": "approve"})
    assert r.status_code == 403
    assert seen("member")[0]["status"] == "pending"


def test_one_organisation_cannot_see_or_decide_anothers_request():
    rid = call("member", "exception.request", ASK).json()["request_id"]
    assert seen("staff", "juniper") == []
    r = call("staff", "exception.decide", {"request_id": rid, "decision": "approve"}, "juniper")
    assert r.status_code == 404
    assert seen("staff", session="someone-else") == []


def test_partner_never_receives_the_member_name_reason_or_note():
    call("partner", "exception.request", ASK)
    row = seen("partner")[0]
    assert row["member"] == "S. O."
    assert not {"reason", "note", "decision_note"} & row.keys()
    assert seen("staff")[0]["note"] == "private note"


@pytest.mark.parametrize("body,field", [
    ({"medicine": "sample-statin", "quantity": 181}, "quantity"),
    ({"medicine": "sample-statin", "quantity": "3"}, "quantity"),
    ({"medicine": "nope", "quantity": 1}, "medicine"),
    ({"quantity": 1}, "medicine"),
    ({"medicine": "sample-statin", "quantity": 1, "price": 0}, "price"),
])
def test_a_wrong_input_names_its_field(body, field):
    r = call("member", "price.check", body)
    assert r.status_code == 422
    assert r.json()["error"]["field"] == field


def test_declining_needs_a_reason():
    rid = call("member", "exception.request", ASK).json()["request_id"]
    r = call("staff", "exception.decide", {"request_id": rid, "decision": "decline"})
    assert r.json()["error"]["field"] == "note"


def test_contract_lists_only_what_the_role_may_call():
    ids = [i["id"] for i in
           client.get("/api/harbor/interactions", headers=head("member")).json()]
    assert ids == ["price.check", "exception.request"]


def test_price_answers_at_once_and_large_bodies_are_refused():
    r = call("member", "price.check", {"medicine": "sample-statin", "quantity": 30}).json()
    assert r["status"] == "done" and "$1.26 of $6.30" in r["message"]
    assert call("member", "price.check", {"medicine": "x" * 5000}).status_code == 413
