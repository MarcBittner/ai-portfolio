import pytest
from fastapi.testclient import TestClient

from conduitcheck.app import app

client = TestClient(app)


def state(who=client):
    return who.get("/api/state").json()


def apply(draft, base_version, who=client):
    return who.post("/api/apply", json={"change": state(who)["drafts"][draft], "base_version": base_version})


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "conduit" in client.get("/").text


def test_apply_refuses_a_blocked_change_and_leaves_the_config_alone():
    start = state()["version"]
    response = apply("requested", start)
    assert response.status_code == 409
    assert "BLOCKED" in response.json()["detail"]
    assert state()["version"] == start


def test_apply_then_stale_apply_then_reset():
    start = state()["version"]
    done = apply("jump_host", start)
    assert done.status_code == 200
    assert "delete 8" in done.json()["rollback"]
    assert state()["version"] != start
    stale = apply("jump_host", start)
    assert stale.status_code == 409
    assert "changed since you checked" in stale.json()["detail"]
    client.post("/api/reset")
    assert len(state()["policies"]) == 7
    assert state()["version"] == start


def test_the_request_is_still_blocked_after_the_fix_was_applied():
    apply("jump_host", state()["version"])
    report = client.post("/api/check", json={"change": state()["drafts"]["requested"]}).json()
    assert report["verdict"] == "BLOCKED"
    assert report["violations"][0]["policy_id"] == 9


def test_one_visitor_does_not_change_the_firewall_of_another():
    other = TestClient(app)
    assert apply("jump_host", state()["version"]).status_code == 200
    assert len(state()["policies"]) == 8
    assert len(state(other)["policies"]) == 7
    other.post("/api/reset")
    assert len(state()["policies"]) == 8


def test_old_visitors_are_forgotten_so_memory_stays_bounded(monkeypatch):
    monkeypatch.setattr("conduitcheck.app.MAX_VISITORS", 3)
    visitors = [TestClient(app) for _ in range(5)]
    for who in visitors:
        assert apply("jump_host", state(who)["version"], who).status_code == 200
    assert [len(state(who)["policies"]) for who in visitors] == [7, 7, 8, 8, 8]


def test_bad_input_is_answered_in_words():
    response = client.post("/api/check", json={"change": "config router static\nend\n"})
    assert response.status_code == 422
    assert "line 1" in response.json()["detail"]
    look = {"change": "", "src": "a", "dst": "b", "proto": "tcp", "port": 1}
    for path, body, words in (
        ("/api/check", {"change": "x" * 20000}, "8,000 characters"),
        ("/api/check", {"change": 5}, "could not be read"),
        ("/api/lookup", look, "IPv4"),
        ("/api/lookup", {**look, "port": 70000}, "0 to 65535"),
        ("/api/lookup", {**look, "port": None}, "0 to 65535"),
        ("/api/lookup", {**look, "change": "nonsense"}, "The proposed change cannot be read"),
    ):
        response = client.post(path, json=body)
        assert response.status_code == 422
        assert words in response.json()["detail"]
    assert client.post("/api/check", content='{"change":"config \\ud800"}').status_code == 422
    assert client.post("/api/check", json={"change": "x" * 100_000}).status_code == 413


def test_the_page_shows_the_objects_a_reader_needs_to_redo_the_sums():
    now = state()
    assert {"name": "h-safety-plc", "value": "10.20.0.40"} in now["objects"]
    assert {"name": "grp-ews", "value": "h-ews"} in now["objects"]
    assert {"name": "ENIP", "value": "tcp/44818, udp/2222"} in now["objects"]
    assert now["conduits"][0]["text"] == "10.10.0.0/16 → 10.35.0.10, tcp/443"
    assert now["zones"][1]["subnet"] == "10.10.0.0/16"
