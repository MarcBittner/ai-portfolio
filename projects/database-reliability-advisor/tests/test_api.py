def _inv(client, sid="missing-index"):
    r = client.post("/api/investigations", json={"scenario": sid})
    assert r.status_code == 200
    return r.json()


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Database reliability advisor" in client.get("/").text


def test_six_scenarios_three_guided(client):
    s = client.get("/api/scenarios").json()
    assert len(s) == 6 and sum(x["guided"] for x in s) == 3


def test_mutating_action_needs_approval_and_is_audited(client):
    inv = _inv(client)
    assert inv["proposal"]["status"] == "pending"
    before = len(client.get("/api/audit").json())
    r = client.post(f"/api/investigations/{inv['id']}/approve").json()
    assert r["proposal"]["status"] == "executed (simulated)"
    assert r["audit"]["statement"].startswith("CREATE INDEX CONCURRENTLY")
    assert len(client.get("/api/audit").json()) == before + 1
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409


def test_reject_does_not_execute(client):
    inv = _inv(client, "replica-lag")
    r = client.post(f"/api/investigations/{inv['id']}/reject").json()
    assert r["proposal"]["status"] == "rejected"
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409


def test_false_alarm_has_nothing_to_approve(client):
    inv = _inv(client, "backup-blip")
    assert inv["proposal"] is None
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409


def test_every_evidence_link_resolves(client):
    for sid in ("missing-index", "backup-blip", "parameter-drift"):
        inv = _inv(client, sid)
        for cid in inv["conclusion"]["evidence"]:
            assert client.get(f"/api/investigations/{inv['id']}/cells/{cid}").status_code == 200
        assert client.get(f"/api/skills/{inv['conclusion']['skill']}").status_code == 200


def test_index_advice_offline_updates_the_proposal_and_only_for_indexes(client):
    inv = _inv(client)
    r = client.post(f"/api/investigations/{inv['id']}/index-advice").json()
    assert r["source"] == "deterministic" and "no model answered" in r["label"]
    other = _inv(client, "replica-lag")
    assert client.post(f"/api/investigations/{other['id']}/index-advice").status_code == 409
    client.post(f"/api/investigations/{inv['id']}/reject")
    assert client.post(f"/api/investigations/{inv['id']}/index-advice").status_code == 409


def test_edited_tool_call_reruns_and_bad_edit_is_422(client):
    ok = client.post("/api/tools", json={"scenario": "missing-index", "spec": {
        "tool": "slow_queries", "host": "pg-orders-1", "group_by": "app"}})
    assert ok.status_code == 200 and ok.json()["rows"]
    assert client.post("/api/tools", json={"scenario": "missing-index",
                                           "spec": {"tool": "rm"}}).status_code == 422
    assert client.post("/api/tools", json={"scenario": "nope", "spec": {}}).status_code == 404


def test_eval_endpoint_passes(client):
    assert client.get("/api/eval").json()["passed"]
