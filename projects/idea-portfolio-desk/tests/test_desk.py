from datetime import date

from fastapi.testclient import TestClient

from ideadesk.api import app

c = TestClient(app)
TODAY = "2026-03-02"
LAB = "Hands-on lab: attacking and defending AI agents"


def state(**change):
    return {**c.get(f"/api/seed?today={TODAY}").json(), "today": TODAY, **change}


def verdicts(s):
    return {r["title"]: r["verdict"] for r in c.post("/api/board", json=s).json()["rows"]}


def approve(s, title=LAB, **change):
    body = {**s, "title": title, "owner": "Curriculum lead", "launch": "2026-06-01", **change}
    return c.post("/api/approve", json=body)


def test_ideas_are_fitted_into_what_is_left_of_each_plan():
    out = c.post("/api/board", json=state()).json()
    assert [r["score"] for r in out["rows"]] == sorted((r["score"] for r in out["rows"]), reverse=True)
    assert all(u["free"] >= 0 for u in out["units"])
    got = {r["title"]: r["verdict"] for r in out["rows"]}
    assert got["Post-quantum migration workshop"] == "Wait for capacity"
    assert got["A summit on the future of everything AI"] == "Shape first"
    assert got["Weekly video on the newest model releases"] == "Park"


def test_weights_change_the_order():
    s = state(weights={"viability": 0, "measurability": 0, "impact": 10})
    assert c.post("/api/board", json=s).json()["rows"][0]["title"] == "Free incident playbook for small water utilities"


def test_approval_makes_a_project_with_dates_and_takes_capacity():
    s = state()
    r = approve(s)
    assert r.status_code == 200
    project = r.json()
    assert project["milestones"][-2] == {"name": "Launch", "due": "2026-06-01"}
    after = c.post("/api/board", json={**s, "projects": [project]}).json()
    assert LAB not in [x["title"] for x in after["rows"]]


def test_approval_needs_owner_measure_and_a_reason_to_override():
    s = state()
    assert approve(s, owner="").json()["detail"].startswith("owner:")
    assert approve(s, "A summit on the future of everything AI").json()["detail"].startswith("measure:")
    quantum = "Post-quantum migration workshop"
    assert approve(s, quantum).json()["detail"].startswith("override:")
    assert approve(s, quantum, override="A customer pays for it this quarter").status_code == 200


def test_followups_and_brief_name_late_owners():
    s = state()
    owners = [f["owner"] for f in c.post("/api/board", json=s).json()["followups"]]
    assert owners == ["Research director", "Product lead"]
    text = c.post("/api/brief", json=s).json()["text"]
    assert "## Late actions\n- Research director: 1" in text
    assert date.fromisoformat(TODAY).isoformat() in text


def test_zero_weights_and_page():
    r = c.post("/api/board", json=state(weights={"viability": 0, "measurability": 0, "impact": 0}))
    assert r.status_code == 409 and r.json()["detail"].startswith("weights:")
    assert c.get("/").status_code == 200
