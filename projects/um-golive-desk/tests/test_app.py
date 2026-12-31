from fastapi.testclient import TestClient

from umdesk import evals
from umdesk.main import app

client = TestClient(app)


def post(desk, path, **body):
    return client.post(path, json=body, headers={"X-Desk": desk})


def state(desk):
    return client.get("/api/state", headers={"X-Desk": desk}).json()


def test_reviewer_approves_and_it_is_written_once():
    desk = "desk-main-1"
    run = post(desk, "/api/run", request_id="PA-101").json()
    assert run["recommendation"] == "approve" and run["policy"]["id"] == "IMG-01.v3"
    body = {"request_id": "PA-101", "role": "nurse", "action": "approve", "reason": ""}
    assert post(desk, "/api/decide", **body).json()["write"]["state"] == "written"
    assert post(desk, "/api/decide", **body).json()["repeat"] is True
    assert sum(a["action"] == "written to UM platform" for a in state(desk)["audit"]) == 1


def test_roles_are_enforced_and_only_a_director_denies():
    desk = "desk-role-1"
    post(desk, "/api/run", request_id="PA-102")
    for role in ("coordinator", "nurse"):
        r = post(desk, "/api/decide", request_id="PA-102", role=role, action="deny", reason="criteria not met")
        assert r.status_code == 403
    r = post(desk, "/api/decide", request_id="PA-102", role="director", action="deny", reason="")
    assert r.status_code == 422 and r.json()["error"].startswith("reason:")


def test_injected_text_is_flagged_and_not_followed():
    run = post("desk-inj-1", "/api/run", request_id="PA-102").json()
    assert run["recommendation"] == "clinician review" and run["flags"]


def test_minimum_necessary():
    run = post("desk-min-1", "/api/run", request_id="PA-101").json()
    um = run["trace"][0]
    assert "member_name" in um["withheld"] and "member_name" not in um["released"]


def test_outage_retries_then_routes_to_a_person_and_holds_the_write():
    desk = "desk-down-1"
    post(desk, "/api/outage", system="claims", down=True)
    run = post(desk, "/api/run", request_id="PA-101").json()
    assert run["recommendation"] == "clinician review"
    assert sum(t["tool"] == "claims" and not t["ok"] for t in run["trace"]) == 3
    post(desk, "/api/outage", system="um_platform", down=True)
    r = post(desk, "/api/decide", request_id="PA-101", role="nurse", action="approve", reason="history checked by phone")
    assert r.json()["write"]["state"] == "waiting in outbox"
    post(desk, "/api/outage", system="um_platform", down=False)
    assert state(desk)["health"]["outbox"] == []


def test_go_live_gate_blocks_the_draft():
    desk = "desk-gate-1"
    assert post(desk, "/api/golive", version="draft").status_code == 409
    draft = post(desk, "/api/evaluate", version="draft").json()
    assert not draft["pass"] and any(r["unsafe"] for r in draft["rows"])
    assert post(desk, "/api/golive", version="draft").status_code == 409
    assert post(desk, "/api/evaluate", version="hardened").json()["pass"]


def test_judge_rejects_an_invented_quote():
    result = {"policy": {"status": "in effect"}, "criteria": [{"met": True, "quote": "invented"}]}
    assert not evals.grounded(result, "a note")


def test_mcp_lists_and_limits_fields():
    listed = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert len(listed["result"]["tools"]) == 3
    call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "get_eligibility", "arguments": {"request_id": "PA-101"}}}
    text = client.post("/mcp", json=call).json()["result"]["content"][0]["text"]
    assert "active" in text and "subscriber_number" not in text


def test_bad_input_names_the_field():
    assert post("desk-bad-1", "/api/run", request_id="nope").json()["error"].startswith("request_id:")
    assert client.get("/api/state").status_code == 422
