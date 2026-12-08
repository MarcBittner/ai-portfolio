import pytest
from fastapi.testclient import TestClient

from codingevals import registry
from codingevals.api import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    registry.reset()
    return TestClient(app)


def test_health_and_page(client):
    assert client.get("/health").json()["ok"] is True
    assert "Clinical note coding" in client.get("/").text


def test_overview_and_eval(client):
    ov = client.get("/api/overview").json()
    assert ov["production"] == "v2" and ov["judge"]["ok"] and len(ov["versions"]) == 4
    rep = client.post("/api/eval", json={"version": "v2"}).json()
    assert rep["cases"] == 78 and rep["stored"]["matches"] and rep["model_calls"] == 0
    assert any(c["id"] == "planned-coded" for c in rep["clusters"])


def test_unknown_version_and_case(client):
    assert client.post("/api/eval", json={"version": "v9"}).status_code == 404
    assert client.get("/api/case/nope?version=v2").status_code == 404


def test_case_detail_shows_judge_rationale(client):
    c = client.get("/api/case/crown_planned-0?version=v2").json()
    assert c["fp"] == ["D2740"]
    bad = next(p for p in c["predicted"] if p["code"] == "D2740")
    assert not bad["judge_supported"] and "planned" in bad["judge_why"]


def test_gate_and_promote(client):
    g = client.post("/api/gate", json={"candidate": "v4"}).json()
    assert g["pass"] is False and "diagnostic" in g["failing_slices"]
    r = client.post("/api/promote", json={"version": "v4"})
    assert r.status_code == 409 and client.get("/api/overview").json()["production"] == "v2"
    assert client.post("/api/promote", json={"version": "v3"}).status_code == 200
    assert client.get("/api/overview").json()["production"] == "v3"


def test_cluster_add_persists(client):
    r = client.post("/api/clusters/add", json={"version": "v2", "cluster": "variant-srp"}).json()
    assert r["cases_total"] == 79 and client.get("/api/overview").json()["added"] == 1
    assert client.post("/api/clusters/add", json={"version": "v2", "cluster": "nope"}).status_code == 404


def test_live_without_gateway_is_labelled_offline(client):
    r = client.post("/api/live", json={"case_id": "crown_planned-0", "version": "v2"}).json()
    assert r["model_answered"] is False and "no model answered" in r["source"] and r["graded"]


def test_reset_restores_default_production(client):
    assert client.post("/api/promote", json={"version": "v3"}).status_code == 200
    assert client.get("/api/overview").json()["production"] == "v3"
    assert client.post("/api/reset").json()["production"] == "v2"
    assert client.get("/api/overview").json()["default_production"] == "v2"
