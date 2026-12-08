def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Exchange delivery" in client.get("/").text


def test_catalog(client):
    c = client.get("/api/catalog").json()
    assert len(c["incidents"]) == 35 and len(c["rollouts"]) == 4 and len(c["plans"]) == 2
    assert sum(i["guided"] for i in c["incidents"]) == 3


def test_investigation_conclusions_link_to_resolving_evidence(client):
    v = client.get("/api/incident/dependency_failure-1").json()
    assert v["conclusion"]["root_cause"] == "dependency_failure" and v["conclusion"]["evidence"]
    for eid in v["conclusion"]["evidence"]:
        r = client.get(f"/api/evidence/dependency_failure-1/{eid}")
        assert r.status_code == 200 and r.json()["summary"]
    assert client.get("/api/evidence/dependency_failure-1/metric:nope").status_code == 404
    assert client.get("/api/incident/nope-1").status_code == 404


def test_action_requires_named_approver_then_executes(client):
    v = client.get("/api/incident/bad_deploy-1?session=t1").json()
    aid = v["actions"][0]["id"]
    body = {"sid": "t1", "action_id": aid, "decision": "approve", "approver": ""}
    assert client.post("/api/incident/bad_deploy-1/decide", json=body).status_code == 422
    assert client.get("/api/incident/bad_deploy-1?session=t1").json()["actions"][0]["status"] == "proposed"
    assert client.post("/api/incident/bad_deploy-1/decide", json={**body, "approver": "release lead"}).status_code == 200
    after = client.get("/api/incident/bad_deploy-1?session=t1").json()["actions"][0]["status"]
    assert after.startswith("executed")
    assert client.get("/api/incident/bad_deploy-1?session=other").json()["actions"][0]["status"] == "proposed"
    assert len(client.get("/api/audit?session=t1").json()["audit"]) == 1
    pm = client.get("/api/postmortem/bad_deploy-1?session=t1").json()
    assert pm["needed"] and any("approver" in t["text"] for t in pm["timeline"])


def test_unknown_action_and_bad_decision(client):
    assert client.post("/api/incident/bad_deploy-1/decide", json={"action_id": "zzz", "decision": "approve", "approver": "x y"}).status_code == 404
    assert client.post("/api/incident/bad_deploy-1/decide", json={"action_id": "a", "decision": "maybe"}).status_code == 422


def test_false_alarm_has_no_actions_and_no_postmortem(client):
    v = client.get("/api/incident/false_alarm-1").json()
    assert v["conclusion"]["verdict"] == "no_action" and v["actions"] == []
    assert not client.get("/api/postmortem/false_alarm-1").json()["needed"]


def test_rollout_plan_eval_and_narrate(client):
    assert client.get("/api/rollout/latency-regression").json()["outcome"] == "rolled_back"
    assert client.get("/api/rollout/nope").status_code == 404
    assert client.get("/api/plan/tidy-networking").json()["verdict"] == "block"
    assert client.get("/api/eval").json()["passed"]
    n = client.post("/api/narrate", json={"kind": "rollout", "id": "latency-regression"}).json()
    assert n["tier"] == "offline" and n["grounded"] and "5%" in n["text"]
    assert client.post("/api/narrate", json={"kind": "investigation", "id": "false_alarm-1"}).status_code == 200
    assert client.post("/api/narrate", json={"kind": "postmortem", "id": "bad_deploy-1"}).status_code == 200
    assert client.post("/api/narrate", json={"kind": "bogus", "id": "x"}).status_code == 422
