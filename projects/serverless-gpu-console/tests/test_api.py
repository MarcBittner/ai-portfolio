from conftest import h


def eps(client, key="demo-admin-a"):
    return {e["name"]: e for e in client.get("/api/endpoints", headers=h(key)).json()}


def test_health_and_sample_preloaded(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert set(eps(client)) == {"product-shots", "support-chat", "meeting-notes"}


def test_run_reports_cold_start_then_warm(client):
    e = eps(client)["product-shots"]
    r = client.post(f"/v2/{e['id']}/runsync", json={"input": {"p": 1}, "gap_s": 600}, headers=h())
    assert r.json()["coldStart"] is True and r.json()["delayTime"] >= 28000
    r2 = client.post(f"/v2/{e['id']}/runsync", json={"input": {"p": 1}}, headers=h())
    assert r2.json()["coldStart"] is False


def test_advise_apply_undo_restores_and_audits(client):
    e = eps(client)["support-chat"]
    before = e["config"]
    p = client.post(f"/api/endpoints/{e['id']}/advise", headers=h()).json()
    assert p["advice"]["source"] == "code"
    after = client.post(f"/api/proposals/{p['id']}/apply", json={}, headers=h()).json()
    assert after["config"] != before
    undone = client.post(f"/api/endpoints/{e['id']}/undo", headers=h()).json()
    assert undone["config"] == before
    actions = [a["action"] for a in client.get("/api/audit", headers=h()).json()]
    assert {"advise", "apply", "undo"} <= set(actions)
    applied = next(a for a in client.get("/api/audit", headers=h()).json()
                   if a["action"] == "apply")
    assert applied["source"] == "ai-advisor" and applied["evidence"]


def test_reject_leaves_config_alone(client):
    e = eps(client)["support-chat"]
    p = client.post(f"/api/endpoints/{e['id']}/advise", headers=h()).json()
    client.post(f"/api/proposals/{p['id']}/reject", headers=h())
    assert eps(client)["support-chat"]["config"] == e["config"]
    assert client.post(f"/api/proposals/{p['id']}/apply", json={}, headers=h()).status_code == 422


def test_out_of_quota_manual_edit_rejected(client):
    e = eps(client)["support-chat"]
    r = client.put(f"/api/endpoints/{e['id']}/config", headers=h(),
                   json={"workers_min": 0, "workers_max": 500, "idle_timeout_s": 0})
    assert r.status_code == 422
    assert eps(client)["support-chat"]["config"] == e["config"]


def test_other_tenant_cannot_see_or_touch(client):
    e = eps(client)["support-chat"]
    b = "demo-admin-b"
    assert "support-chat" not in eps(client, b)
    assert client.get(f"/api/endpoints/{e['id']}", headers=h(b)).status_code == 404
    assert client.post(f"/api/endpoints/{e['id']}/advise", headers=h(b)).status_code == 404
    assert client.post(f"/v2/{e['id']}/runsync", json={}, headers=h(b)).status_code == 404
    p = client.post(f"/api/endpoints/{e['id']}/advise", headers=h()).json()
    assert client.post(f"/api/proposals/{p['id']}/apply", json={}, headers=h(b)).status_code == 404
    assert all(a["tenant"] == "team-b" for a in client.get("/api/audit", headers=h(b)).json())


def test_viewer_can_read_and_call_but_not_change(client):
    v = "demo-viewer-a"
    e = eps(client, v)["support-chat"]
    assert client.post(f"/v2/{e['id']}/runsync", json={}, headers=h(v)).status_code == 200
    p = client.post(f"/api/endpoints/{e['id']}/advise", headers=h(v)).json()
    assert client.post(f"/api/proposals/{p['id']}/apply", json={}, headers=h(v)).status_code == 403
    assert client.post(f"/api/endpoints/{e['id']}/undo", headers=h(v)).status_code == 403
    assert client.post("/api/endpoints", headers=h(v),
                       json={"template": "chat-llm", "name": "x"}).status_code == 403


def test_unknown_key_and_template(client):
    assert client.get("/api/endpoints", headers=h("nope")).status_code == 401
    r = client.post("/api/endpoints", headers=h(), json={"template": "nope", "name": "x"})
    assert r.status_code == 422


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["passed"] is True
