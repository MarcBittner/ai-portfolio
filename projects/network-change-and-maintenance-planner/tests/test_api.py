import pytest

from netchange import triage as tg

CR102 = {"id": "CR-102", "kind": "upgrade_nos", "targets": ["spine1"], "start": "14:00"}


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Network change and maintenance planner" in client.get("/").text


def test_assess_and_plan_endpoints(client):
    a = client.post("/api/assess", json=CR102).json()
    assert a["verdict"] == "REJECT" and a["suggested_window"]["start"] == "03:00"
    p = client.post("/api/plan", json=CR102).json()
    assert p["merge_allowed"] is False and "spine1" in p["cli"]


def test_bad_change_is_a_422_not_a_crash(client):
    r = client.post("/api/assess", json={"kind": "upgrade_nos", "targets": ["spine9"], "start": "03:00"})
    assert r.status_code == 422 and "unknown device" in r.json()["error"]
    assert client.post("/api/assess", json={"kind": "upgrade_nos", "targets": ["a"] * 9, "start": "03:00"}).status_code == 422


def test_oversized_body_is_refused(client):
    assert client.post("/api/assess", content=b"x" * 30_000, headers={"content-type": "application/json"}).status_code == 413


def test_brief_offline_is_a_labelled_template(client):
    b = client.post("/api/brief", json=CR102).json()
    assert b["tier"] == "offline" and "Verdict: REJECT" in b["text"]


def test_case_evidence_endpoint(client):
    j = client.get("/api/case/optic_degraded-a").json()
    ref = j["investigation"]["evidence"][0]
    assert client.get("/api/case/optic_degraded-a/ref", params={"ref": ref}).status_code == 200
    assert client.get("/api/case/optic_degraded-a/ref", params={"ref": "log:9999"}).status_code == 404
    assert client.get("/api/case/nope").status_code == 404
    assert "label" not in j["case"]


def test_mutating_action_waits_for_approval_and_is_audited(client):
    p = client.post("/api/actions/optic_degraded-a/propose").json()
    assert p["status"] == "proposed" and p["mutating"] is True
    d = client.post(f"/api/actions/{p['id']}/decide", json={"decision": "approve", "by": "alex"}).json()
    assert d["status"] == "approved" and "simulated" in d["result"]
    assert client.post(f"/api/actions/{p['id']}/decide", json={"decision": "approve"}).status_code == 409
    log = client.get("/api/audit").json()["log"]
    assert [x["event"] for x in log] == ["proposed", "approved"] and log[1]["by"] == "alex"


def test_false_alarm_cannot_be_actioned(client):
    assert client.post("/api/actions/noise-a/propose").status_code == 409


def test_rejected_change_cannot_be_approved(client, monkeypatch):
    p = client.post("/api/actions/optic_degraded-a/propose").json()
    from netchange import actions

    actions.PROPOSALS[p["id"]]["draft_change"] = {**CR102}
    r = client.post(f"/api/actions/{p['id']}/decide", json={"decision": "approve"})
    assert r.status_code == 409 and "cannot be approved" in r.json()["detail"]
    assert actions.PROPOSALS[p["id"]]["status"] == "proposed"
    assert client.get("/api/audit").json()["log"][-1]["event"] == "blocked"


def test_reject_decision_takes_no_action(client):
    p = client.post("/api/actions/mtu_mismatch-a/propose").json()
    d = client.post(f"/api/actions/{p['id']}/decide", json={"decision": "reject"}).json()
    assert d["status"] == "rejected" and d["result"] == "no action taken"


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate"] == "PASS"


@pytest.mark.parametrize("cid", sorted(tg.CASES))
def test_every_case_opens(client, cid):
    assert client.get(f"/api/case/{cid}").status_code == 200
