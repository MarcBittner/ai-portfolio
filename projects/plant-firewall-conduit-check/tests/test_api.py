from fastapi.testclient import TestClient

from conduitcheck import sample
from conduitcheck.app import app

client = TestClient(app)


def version():
    return client.get("/api/state").json()["version"]


def apply(draft, base_version):
    return client.post("/api/apply", json={"change": sample.DRAFTS[draft], "base_version": base_version})


def setup_function():
    client.post("/api/reset")


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "conduit" in client.get("/").text


def test_apply_refuses_a_blocked_change_and_leaves_the_config_alone():
    start = version()
    response = apply("requested", start)
    assert response.status_code == 409
    assert version() == start


def test_apply_then_stale_apply_then_reset():
    start = version()
    done = apply("jump_host", start)
    assert done.status_code == 200
    assert "delete 8" in done.json()["rollback"]
    assert version() != start
    stale = apply("jump_host", start)
    assert stale.status_code == 409
    assert "changed since you checked" in stale.json()["detail"]
    client.post("/api/reset")
    assert len(client.get("/api/state").json()["policies"]) == 7


def test_bad_cli_is_422_with_the_line():
    response = client.post("/api/check", json={"change": "config router static\nend\n"})
    assert response.status_code == 422
    assert "line 1" in response.json()["detail"]
    assert client.post("/api/check", json={"change": "x" * 20000}).status_code == 422
    assert client.post("/api/lookup", json={"change": "", "src": "a", "dst": "b", "proto": "tcp", "port": 1}).status_code == 422
