import pytest
from fastapi.testclient import TestClient

from certrepair.api import create_app


@pytest.fixture(scope="module")
def client(sets_dir):
    return TestClient(create_app(sets_dir))


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Why is this server certificate refused?" in client.get("/").text


def test_the_tour_of_one_sample(client):
    broken = client.post("/api/check", json={"sample": "missing-middle"}).json()
    fixed = client.post("/api/check", json={"sample": "missing-middle", "repaired": True}).json()
    assert not broken["ok"] and fixed["ok"]
    # nothing is remembered: the next visitor sees the broken set again
    assert not client.post("/api/check", json={"sample": "missing-middle"}).json()["ok"]


def test_a_private_key_is_refused_and_not_echoed(client):
    secret = "-----BEGIN PRIVATE KEY-----\nTOPSECRETBYTES\n-----END PRIVATE KEY-----"
    for body in ({"pem": secret}, {"pem": secret, "extra": 1}, {"pem": secret * 3000}):
        answer = client.post("/api/check", json=body)
        assert answer.status_code in (413, 422)
        assert "TOPSECRETBYTES" not in answer.text


@pytest.mark.parametrize("body", [{}, {"sample": "nope"}, {"sample": "../x"}, {"pem": "x" * 70000},
                                  {"pem": 5}, {"sample": "expired", "pem": "x"}])
def test_bad_input_gets_a_plain_refusal(client, body):
    answer = client.post("/api/check", json=body)
    assert answer.status_code == 422
    assert isinstance(answer.json()["detail"], str)


def test_a_huge_body_is_stopped(client):
    assert client.post("/api/check", content=b"x" * 400_000).status_code == 413


def test_the_example_for_the_paste_box_can_be_checked(client):
    example = client.get("/api/example").json()
    assert "PRIVATE KEY" not in example["pem"]
    first = client.post("/api/check", json=example).json()
    assert first["can_trust_root"]
    assert client.post("/api/check", json={**example, "trust_root": True}).json()["ok"]
