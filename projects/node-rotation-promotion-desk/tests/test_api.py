from fastapi.testclient import TestClient

from noderot.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Zero-downtime node rotation" in client.get("/").text


def test_guided_path():
    change = client.post("/api/change", json={"fixes": []}).json()
    assert client.post("/api/naive", json={"env": "staging"}).json()["outage_seconds"]
    fixes = [f["id"] for f in change["environments"]["staging"]["findings"]]
    staged = client.post("/api/rotate", json={"env": "staging", "fixes": fixes}).json()
    assert staged["clean"]
    blocked = client.post("/api/promote", json={"fixes": fixes, "staging_digest": staged["digest"], "approver": "lead"}).json()
    assert not blocked["allowed"]
    fixes += [f["id"] for f in change["environments"]["production"]["findings"]]
    staged = client.post("/api/rotate", json={"env": "staging", "fixes": fixes}).json()
    done = client.post("/api/promote", json={"fixes": fixes, "staging_digest": staged["digest"], "approver": "lead"}).json()
    assert done["allowed"] and done["rotation"]["clean"]


def test_bad_input_is_refused():
    assert client.post("/api/change", json={"fixes": ["rm -rf"]}).status_code == 422
    assert client.post("/api/analyze", json={"yaml": "- not a cluster"}).status_code == 422
    assert client.post("/api/analyze", json={"yaml": "nodes: 99999"}).status_code == 422


def test_own_yaml():
    r = client.post("/api/analyze", json={"yaml": "nodes: 3\nnode_cpu: 8\nworkloads:\n  api: {replicas: 2, min_available: 2}\n"}).json()
    assert r["findings"][0]["id"] == "pdb-blocks-drain:api" and not r["rotation"]["completed"]
