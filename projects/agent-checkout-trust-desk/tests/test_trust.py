import json

from fastapi.testclient import TestClient

from trustdesk import token as tok
from trustdesk.api import app
from trustdesk.cases import CASES

c = TestClient(app)
EXPECTED = {"member": "approve", "guest": "approve", "over_limit": "step_up", "gift_cards": "step_up", "injection": "step_up",
            "ceiling": "deny", "tampered": "deny", "unsigned": "deny", "expired": "deny", "wrong_shop": "deny", "stolen": "deny",
            "replay": "deny"}


def checkout(case, **settings):
    return c.post("/api/checkout", json={"case": case, "order": CASES[case][2], **settings}).json()


def test_every_case_gets_its_decision():
    assert {k: checkout(k)["verdict"] for k in CASES} == EXPECTED


def test_member_gets_member_price_and_reserved_stock_without_login():
    r = checkout("member")
    assert (r["price"], r["member_price"], r["reserved"]) == (108.0, True, True)
    guest = checkout("guest")
    assert (guest["price"], guest["member_price"], guest["reserved"]) == (40.0, False, False)


def test_outage_fails_closed_by_default_and_open_only_when_asked():
    for dep in ("keys", "replay", "risk"):
        assert checkout("member", down=[dep])["verdict"] == "deny"
    assert checkout("member", down=["loyalty"])["verdict"] == "step_up"
    opened = checkout("member", down=["loyalty"], policy={"loyalty": "open"})
    assert (opened["verdict"], opened["price"], opened["reserved"]) == ("approve", 120.0, False)


def test_fail_open_on_keys_believes_nothing_in_the_token():
    r = checkout("tampered", down=["keys"], policy={"keys": "open"})
    assert r["verdict"] == "step_up" and not r["member_price"] and "guest limit" in json.dumps(r["checks"])


def test_suite_shows_what_fail_open_lets_through():
    rows = {r["case"]: r for r in c.post("/api/suite", json={"down": ["replay"], "policy": {"replay": "open"}}).json()}
    assert rows["replay"]["healthy"] == "deny" and rows["replay"]["now"] == "approve"
    assert rows["expired"]["now"] == "deny"


def test_own_token_is_checked_and_a_changed_one_is_refused():
    r = checkout("member")
    body = {"token": r["token"], "session": r["session"], "order": {"amount": 100}}
    assert c.post("/api/verify", json=body).json()["verdict"] == "approve"
    head, claims, sig = r["token"].split(".")
    raised = tok.b64(json.dumps({**json.loads(tok.unb64(claims)), "cap": 9999}).encode())
    assert c.post("/api/verify", json={**body, "token": f"{head}.{raised}.{sig}"}).json()["verdict"] == "deny"
    for junk in ("x", "a.b.c", "W10.W10.W10", "..", "é.é.é"):
        assert c.post("/api/verify", json={**body, "token": junk}).json()["verdict"] == "deny"


def test_bad_values_are_refused():
    for amount in (0, -5, "x", 1e12):
        assert c.post("/api/verify", json={"token": "", "session": "s", "order": {"amount": amount}}).status_code == 422
    assert c.post("/api/checkout", json={"case": "nope", "order": {"amount": 1}}).status_code == 422


def test_records_follow_the_choices():
    text = c.post("/api/records", json={"runtime": "managed_agents", "policy": {"risk": "open"}}).json()["text"]
    assert "Managed Agents" in text and "Risk service: fail open" in text and "verifier at the gateway" in text
    assert "accepted risk while down: risk service" in text
    assert c.get("/.well-known/jwks.json").json()["keys"][0]["alg"] == "RS256"
