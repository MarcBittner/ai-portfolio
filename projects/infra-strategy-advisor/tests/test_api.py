from stratadv import evaluate as ev


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Platform" in client.get("/").text


def test_fleet_and_roadmap(client):
    f = client.get("/api/fleet").json()
    assert len(f["clusters"]) == 6 and f["cost"]["rightsize_usd"] > 0
    r = client.post("/api/roadmap", json={"cost": 5, "reliability": 1, "security": 1}).json()
    assert r["options"][0]["title"].startswith("Right-size")
    assert client.post("/api/roadmap", json={"cost": -1}).status_code == 422


def test_draft_offline_is_labelled(client):
    d = client.post("/api/roadmap/draft", json={}).json()
    assert d["tier"] == "offline" and d["grounded"] and "[F1]" in d["rationale"]


def test_case_flow(client):
    assert len(client.get("/api/cases").json()["cases"]) == 14
    c = client.get("/api/case/INC-201").json()
    assert c["investigation"]["cause"] == "autoscaler_ceiling" and "label" not in c["case"]
    assert client.get("/api/case/INC-201/ref", params={"ref": "signal:pending_pods"}).json()["value"] == 14
    assert client.get("/api/case/INC-201/ref", params={"ref": "signal:nope"}).status_code == 404
    assert client.get("/api/case/NOPE").status_code == 404
    assert client.get("/api/case/INC-201/opinion").json()["status"] == "offline"
    assert client.get("/api/case/INC-201/brief").json()["tier"] == "offline"


def test_propose_decide_audit(client):
    p = client.post("/api/actions/INC-205/propose").json()
    bad = client.post(f"/api/actions/{p['id']}/decide", json={"decision": "approve", "by": "platform-oncall"})
    assert bad.status_code == 409
    ok = client.post(f"/api/actions/{p['id']}/decide", json={"decision": "approve", "by": "security-oncall"})
    assert ok.json()["status"] == "approved"
    a = client.get("/api/audit").json()
    assert [x["event"] for x in a["log"]] == ["proposed", "blocked", "approved"]
    assert client.post("/api/actions/INC-213/propose").status_code == 409


def test_eval_gate(client):
    assert client.get("/api/eval").json()["gate"] == "PASS"
    assert ev.main.__name__ == "main"
