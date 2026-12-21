from conftest import as_


def test_health_names_store(client):
    r = client.get("/health").json()
    assert r["ok"] and "mongomock" in r["store"]


def test_unknown_user_is_401(client):
    assert client.get("/api/me", headers=as_("nobody")).status_code == 401


def test_goal_weights_stop_at_100(client):
    ok = client.post("/api/goals", json={"title": "Extra", "weight": 30}, headers=as_("ana"))
    assert ok.status_code == 201
    over = client.post("/api/goals", json={"title": "Too much", "weight": 30}, headers=as_("ana"))
    assert over.status_code == 409 and "limit is 100" in over.json()["detail"]


def test_only_owner_updates_progress(client):
    gid = client.get("/api/employees/ana", headers=as_("ana")).json()["goals"][0]["_id"]
    assert client.patch(f"/api/goals/{gid}", json={"progress": 70}, headers=as_("ben")).status_code == 403
    r = client.patch(f"/api/goals/{gid}", json={"progress": 70}, headers=as_("ana"))
    assert r.json()["progress"] == 70


def test_goals_are_private_to_owner_manager_and_hr(client):
    assert client.get("/api/employees/ana", headers=as_("ben")).status_code == 403
    assert client.get("/api/employees/ana", headers=as_("mira")).status_code == 403
    assert client.get("/api/employees/ana", headers=as_("dev")).status_code == 200
    assert client.get("/api/employees/ana", headers=as_("hana")).status_code == 200


def test_manager_review_waits_for_self_review(client):
    body = {"rating": 3, "text": "Steady quarter overall."}
    early = client.post("/api/employees/cy/reviews/manager", json=body, headers=as_("dev"))
    assert early.status_code == 409
    assert client.post("/api/employees/cy/reviews/self", json=body, headers=as_("cy")).status_code == 201
    assert client.post("/api/employees/cy/reviews/manager", json=body, headers=as_("dev")).status_code == 201


def test_review_cannot_be_written_twice_or_by_wrong_person(client):
    body = {"rating": 4, "text": "Good work this half."}
    assert client.post("/api/employees/ana/reviews/self", json=body, headers=as_("ana")).status_code == 409
    assert client.post("/api/employees/ben/reviews/manager", json=body, headers=as_("mira")).status_code == 403


def test_short_review_is_rejected(client):
    r = client.post("/api/employees/cy/reviews/self", json={"rating": 3, "text": "ok"}, headers=as_("cy"))
    assert r.status_code == 422


def test_closed_cycle_is_read_only(client):
    assert client.post("/api/cycle/status", json={"status": "closed"}, headers=as_("hana")).status_code == 200
    r = client.post("/api/goals", json={"title": "Late", "weight": 5}, headers=as_("ana"))
    assert r.status_code == 409 and "read-only" in r.json()["detail"]
    assert client.post("/api/cycle/status", json={"status": "open"}, headers=as_("hana")).status_code == 200


def test_only_hr_changes_cycle_and_sees_summary(client):
    assert client.post("/api/cycle/status", json={"status": "closed"}, headers=as_("dev")).status_code == 403
    assert client.get("/api/summary", headers=as_("dev")).status_code == 403


def test_summary_aggregates_per_team(client):
    teams = {t["team"]: t for t in client.get("/api/summary", headers=as_("hana")).json()["teams"]}
    assert teams["Support"]["people"] == 3 and teams["Field Ops"]["people"] == 3
    assert teams["Support"]["self_done"] == 2 and teams["Support"]["mgr_done"] == 1
    assert teams["Field Ops"]["self_done"] == 1


def test_audit_records_writes(client):
    client.post("/api/goals", json={"title": "Logged", "weight": 5}, headers=as_("ana"))
    actions = [e["action"] for e in client.get("/api/audit", headers=as_("ana")).json()["entries"]]
    assert "goal.add" in actions


def test_hr_and_managers_have_no_goals_or_self_review(client):
    assert client.post("/api/goals", json={"title": "x", "weight": 5}, headers=as_("hana")).status_code == 403
    body = {"rating": 3, "text": "Not an employee."}
    assert client.post("/api/employees/dev/reviews/self", json=body, headers=as_("dev")).status_code == 403


def test_index_versions_the_script_so_edge_caches_cannot_serve_a_stale_one(client):
    html = client.get("/").text
    assert "__V__" not in html and "/static/app.js?v=" in html
