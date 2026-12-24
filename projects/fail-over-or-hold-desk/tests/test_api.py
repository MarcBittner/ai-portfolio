from fastapi.testclient import TestClient
from helpers import conf, scenario

from holdesk.main import app

client = TestClient(app)


def body(**kw):
    return scenario(**kw).model_dump(mode="json")


def test_health():
    assert client.get("/health").status_code == 200


def test_sample_can_be_assessed():
    s = client.get("/api/sample").json()
    r = client.post("/api/assess", json=s)
    assert r.status_code == 200
    assert r.json()["outlook"]


def test_fix_changes_only_the_config_it_was_given():
    s = body(west_conf=conf(cert=1))
    fixed = client.post("/api/fix", json={"scenario": s, "fix_id": "a:cert"}).json()
    assert "1798675200" in fixed["west_conf"]
    assert client.post("/api/assess", json=s).json()["services"][0]["fixes"]
    assert client.post("/api/fix", json={"scenario": s, "fix_id": "a:none"}).status_code == 409


def test_bad_input_is_explained():
    r = client.post("/api/assess", json=body(west_conf="not a config"))
    assert r.status_code == 422
    assert "West" in r.json()["detail"]
    bad = body()
    bad["services"][0]["east_users"] = -5
    r = client.post("/api/assess", json=bad)
    assert r.status_code == 422
    assert "east_users" in r.json()["detail"]


def test_not_a_number_is_refused_with_an_answer():
    raw = client.post("/api/assess", content=b'{"repair": NaN}', headers={"content-type": "application/json"})
    assert raw.status_code == 422


def test_oversized_body_is_refused():
    assert client.post("/api/assess", content=b"x" * 3_000_001).status_code == 413


def test_virtuals_of_a_pasted_config():
    r = client.post("/api/virtuals", json={"conf": conf()})
    assert r.json() == {"virtuals": ["vs_a"]}


def test_an_empty_name_is_explained_in_the_words_of_the_screen():
    r = client.post("/api/assess", json=body() | {"west_name": " "})
    assert r.status_code == 422
    assert r.json()["detail"].startswith("The name of the standby site is empty.")
