def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_run_decide_and_audit(client):
    r = client.post("/api/run", json={"kind": "change", "id": "c1"}).json()
    assert r["chosen"] == "deterministic" and r["deterministic"]["verdict"] == "promote"
    assert client.post("/api/decide", json={"run": r["run"], "approve": True}).json()["simulated"]
    assert client.post("/api/decide", json={"run": r["run"], "approve": True}).status_code == 409
    assert client.get("/api/audit").json()[-1]["item"] == "c1"


def test_nothing_to_approve(client):
    r = client.post("/api/run", json={"kind": "change", "id": "c3"}).json()
    assert client.post("/api/decide", json={"run": r["run"], "approve": True}).status_code == 404
    r = client.post("/api/run", json={"kind": "dispute", "id": "d3"}).json()
    assert client.post("/api/decide", json={"run": r["run"], "approve": True}).status_code == 404


def test_model_unavailable_falls_back_labelled(client):
    r = client.post("/api/run", json={"kind": "dispute", "id": "d1", "use_model": True}).json()
    assert r["chosen"] == "deterministic" and "No usable model answer" in r["model"]["label"]


def test_unknown_item(client):
    assert client.post("/api/run", json={"kind": "change", "id": "zz"}).status_code == 404


def test_bad_proposals_over_api(client):
    for kind in ("change", "dispute"):
        for b in client.get(f"/api/bad-proposals/{kind}").json():
            assert client.post("/api/bad-proposals", json={"kind": kind, "id": b["id"]}).json()["accepted"] is False
