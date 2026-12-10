from fastapi.testclient import TestClient

from firstweeks.api import app

client = TestClient(app)


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["ok"]
    assert "inherited codebase" in client.get("/").text
    for c in client.get("/api/companies").json():
        assert client.get(f"/api/companies/{c['id']}/plan").json()["gaps"]
        assert client.get(f"/api/companies/{c['id']}/patches/a").json()["verdict"] == "ship"
        assert client.get(f"/api/companies/{c['id']}/patches/b").json()["verdict"] == "blocked"
        assert "template" in client.post(f"/api/companies/{c['id']}/note").json()["source"]


def test_pasted_paths():
    body = client.post("/api/scan-paths", json={"paths": "README.md\n.github/workflows/ci.yml\n"}).json()
    ids = {g["id"] for g in body["gaps"]}
    assert "deploy" in ids and "ci" not in ids and "secrets" not in ids
    assert client.post("/api/scan-paths", json={"paths": "  "}).status_code == 422


def test_unknown_ids_are_404():
    assert client.get("/api/companies/nope/plan").status_code == 404
    assert client.get("/api/companies/kennel/patches/z").status_code == 404
