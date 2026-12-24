import pytest
from fastapi.testclient import TestClient

from failovergate.main import app

client = TestClient(app)


@pytest.fixture
def cut_off():
    return client.get("/api/incidents/cut-off").json()


def test_guided_path(cut_off):
    assert client.post("/api/decide", json=cut_off).json()["verdict"] == "stop"
    assert client.post("/api/script", json=cut_off).status_code == 409
    b = client.post("/api/act/close_renewals", json=cut_off).json()
    b = client.post("/api/act/jump", json=b).json()
    assert client.post("/api/decide", json=b).json()["verdict"] == "go"
    assert client.post("/api/script", json=b).text.startswith("#!/usr/bin/env bash")
    # Nothing is kept on the server, so the next visitor starts from the untouched sample.
    assert client.get("/api/incidents/cut-off").json()["now"] == "2026-03-12T03:14:30Z"


def test_every_offered_step_works():
    for i in client.get("/api/incidents").json():
        b = client.get(f"/api/incidents/{i['case']}").json()
        for n in client.post("/api/decide", json=b).json()["next"]:
            assert client.post(f"/api/act/{n['action']}", json=b).status_code == 200


def test_refusals(cut_off):
    assert client.get("/api/incidents/nope").status_code == 404
    assert client.post("/api/act/read_disk", json=cut_off).status_code == 409
    assert client.post("/api/act/explode", json=cut_off).status_code == 409
    assert client.post("/api/decide", json={**cut_off, "now": "yesterday"}).status_code == 422
    assert client.post("/api/decide", json={**cut_off, "validator": "$(id)"}).status_code == 422
    assert client.post("/api/decide", json={"now": 1}).status_code == 422
    assert client.post("/api/decide", content=b"x" * 400_000).status_code == 413
    broken = {**cut_off, "artefacts": {**cut_off["artefacts"], "metrics": {"captured_at": cut_off["now"], "text": "x"}}}
    r = client.post("/api/rehearse", json=broken)
    assert r.status_code == 422 and "metrics" in r.json()["detail"]
    assert client.post("/api/act/minute", json=broken).status_code == 409


def test_missing_parts_are_refusals_not_crashes(cut_off):
    kube = {**cut_off["artefacts"]["kube"]}
    kube["text"] = kube["text"].replace('"Ready"', '"DiskPressure"')
    r = client.post("/api/decide", json={**cut_off, "artefacts": {**cut_off["artefacts"], "kube": kube}})
    assert r.json()["problems"]["kube"] == "field 'Ready' is missing"
    empty = {"captured_at": cut_off["now"], "text": '{"InstanceStatuses": []}'}
    assert client.post("/api/act/stop_host", json={**cut_off, "artefacts": {**cut_off["artefacts"], "host": empty}}).status_code == 409


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Validator failover gate" in client.get("/").text
