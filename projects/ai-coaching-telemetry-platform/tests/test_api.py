from conftest import LEAD, U1, U6


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "AI coaching" in client.get("/").text


def test_identity_required(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/rollup").status_code == 401
    assert client.get("/api/me", headers={"X-Demo-Role": "user", "X-Demo-User": "nope"}).status_code == 401


def test_transcripts_are_private(client):
    assert client.get("/api/sessions/g-u01-1", headers=U1).status_code == 200
    assert client.get("/api/sessions/g-u01-1", headers=LEAD).status_code == 403
    assert client.get("/api/sessions/g-u01-1", headers=U6).status_code == 403
    assert client.get("/api/sessions/nope", headers=U1).status_code == 404


def test_denials_are_audited(client):
    client.get("/api/sessions/g-u01-1", headers=LEAD)
    client.get("/api/sessions/g-u01-1", headers=U6)
    actions = client.get("/api/audit/summary", headers=LEAD).json()["actions"]
    assert actions["denied"] == 2


def test_leader_cannot_use_personal_endpoints_or_filter_by_person(client):
    assert client.get("/api/me", headers=LEAD).status_code == 403
    assert client.post("/api/sessions/g-u01-1/extract", json={}, headers=LEAD).status_code == 403
    assert client.get("/api/rollup?user=u01", headers=LEAD).status_code == 422
    assert client.get("/api/rollup", headers=U1).status_code == 403


def test_extract_accept_edit_undo_flow_updates_rollup_and_audit(client):
    def n_events():
        from coachtel import api
        return api.plat.telemetry.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    base = n_events()
    x = client.post("/api/sessions/g-u01-1/extract", json={"mode": "rules"}, headers=U1).json()
    assert x["extraction"]["tier"] == "offline rules"
    props = x["proposals"]
    assert {p["skill"] for p in props} == {"context", "specificity", "verification", "iteration"}
    assert n_events() == base
    pid = props[0]["id"]
    client.post(f"/api/signals/{pid}/accept", json={}, headers=U1)
    assert n_events() == base + 1
    client.post(f"/api/signals/{pid}/edit", json={"level": 1}, headers=U1)
    row = next(p for p in client.get("/api/sessions/g-u01-1", headers=U1).json()["proposals"] if p["id"] == pid)
    assert (row["level"], row["source"], row["status"]) == (1, "edited", "accepted")
    client.post(f"/api/signals/{pid}/undo", json={}, headers=U1)
    client.post(f"/api/signals/{pid}/undo", json={}, headers=U1)
    row = next(p for p in client.get("/api/sessions/g-u01-1", headers=U1).json()["proposals"] if p["id"] == pid)
    assert row["status"] == "proposed" and n_events() == base
    assert client.post(f"/api/signals/{pid}/undo", json={}, headers=U1).status_code == 409
    actions = [a["action"] for a in client.get("/api/me", headers=U1).json()["audit"]]
    assert {"extract", "accept", "edit", "undo"} <= set(actions)


def test_reject_never_reaches_telemetry(client):
    from coachtel import api
    base = api.plat.telemetry.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    props = client.post("/api/sessions/g-u01-2/extract", json={"mode": "rules"}, headers=U1).json()["proposals"]
    for p in props:
        client.post(f"/api/signals/{p['id']}/reject", json={}, headers=U1)
    assert api.plat.telemetry.execute("SELECT COUNT(*) FROM events").fetchone()[0] == base


def test_cannot_reextract_over_accepted(client):
    props = client.post("/api/sessions/g-u01-1/extract", json={"mode": "rules"}, headers=U1).json()["proposals"]
    client.post(f"/api/signals/{props[0]['id']}/accept", json={}, headers=U1)
    assert client.post("/api/sessions/g-u01-1/extract", json={"mode": "rules"}, headers=U1).status_code == 409


def test_other_user_cannot_act_on_signal(client):
    props = client.post("/api/sessions/g-u01-1/extract", json={"mode": "rules"}, headers=U1).json()["proposals"]
    assert client.post(f"/api/signals/{props[0]['id']}/accept", json={}, headers=U6).status_code == 403


def test_consent_toggle_changes_rollup(client):
    before = client.get("/api/rollup", headers=LEAD).json()["org"]["n_users"]
    client.put("/api/me/consent", json={"shared": False}, headers=U1)
    assert client.get("/api/rollup", headers=LEAD).json()["org"]["n_users"] == before - 1
    client.put("/api/me/consent", json={"shared": True}, headers=U1)
    assert client.get("/api/rollup", headers=LEAD).json()["org"]["n_users"] == before


def test_eval_endpoint_gate_and_invariants(client):
    e = client.get("/api/eval", headers=LEAD).json()
    assert e["extractor"]["gate_ok"]
    assert all(c["ok"] for c in e["privacy"])
    assert e["validity"]["flat_control_not_flagged"] and e["validity"]["improving_teams_flagged"]
