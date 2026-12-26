from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from lockcheck.main import app

client = TestClient(app)


def test_the_guided_path_ends_ready():
    work = client.get("/api/sample").json()
    assert client.post("/api/check", json=work).json()["ready"] is False
    for cid in ("R1", "G2", "R2", "R5"):
        work["script"] = client.post("/api/repairs", json={"work": work, "id": cid}).json()[0]["script"]
    assert client.post("/api/check", json=work).json()["ready"] is True


def test_visitors_do_not_see_each_other():
    a = client.get("/api/sample").json()
    b = {**a, "checks": a["checks"][:2]}
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda w: len(client.post("/api/check", json=w).json()["checks"]), [a, b] * 8))
    assert got == [len(a["checks"]), 2] * 8


def test_faults_are_told_in_words():
    work = client.get("/api/sample").json()
    r = client.post("/api/check", json={**work, "script": "hello"})
    assert r.status_code == 422 and "no start_agent block" in r.json()["detail"]
    r = client.post("/api/read", json={"script": work["script"], "text": "Be nice"})
    assert r.status_code == 422 and "No action of the script fits" in r.json()["detail"]
    assert client.post("/api/check", content="x" * 250_001).status_code == 413
    assert client.post("/api/repairs", json={"work": work, "id": "gone"}).json() == []
