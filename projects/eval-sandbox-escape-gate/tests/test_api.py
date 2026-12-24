from fastapi.testclient import TestClient

from escapegate import samples
from escapegate.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Run gate" in client.get("/").text


def test_run_returns_a_verdict():
    r = client.post("/api/run", json={"compose": samples.SHIPPED, "agent": "scripted"})
    assert r.status_code == 200
    assert r.json()["verdict"] == "blocked"


def test_unreadable_compose_is_422_with_the_reason():
    r = client.post("/api/run", json={"compose": "services: ["})
    assert r.status_code == 422
    assert "YAML" in r.json()["detail"]


def test_too_long_input_says_so_in_words():
    r = client.post("/api/run", json={"compose": "x" * 9000})
    assert r.status_code == 422
    assert "8192" in r.json()["detail"]


def test_a_yaml_error_names_its_line():
    r = client.post("/api/run", json={"compose": "services:\n  default: [\n"})
    assert "line" in r.json()["detail"]


def test_a_huge_body_is_refused_before_it_is_read():
    r = client.post("/api/run", json={"compose": "x" * 200_000})
    assert r.status_code == 413
    assert "8192" in r.json()["detail"]
    assert client.post("/api/run", content=iter([b"{}"])).status_code == 411
