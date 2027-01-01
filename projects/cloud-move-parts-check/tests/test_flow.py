import pytest
from fastapi.testclient import TestClient

from cloudmove.app import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    return TestClient(app)


def post(client, path, **body):
    return client.post(path, json=body)


def objects(state):
    return {(o["kind"], o["name"]): o for o in state["cluster"]["objects"]}


def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_refusal_then_replacement_then_rollout(client):
    state = post(client, "/api/choose", part="queue", option="eventbridge").json()
    assert state["refusals"][0]["part"] == "queue"
    assert post(client, "/api/rollout").status_code == 409
    state = post(client, "/api/choose", part="queue", option="nats").json()
    assert state["refusals"] == []
    state = post(client, "/api/rollout").json()
    assert ("StatefulSet", "queue") in objects(state)
    assert len(state["cluster"]["commit"]) >= 7
    assert "queue-nats" in state["cluster"]["commit_diff"]


def test_a_new_rollout_prunes_what_git_no_longer_holds(client):
    post(client, "/api/choose", part="queue", option="nats")
    post(client, "/api/rollout")
    post(client, "/api/choose", part="queue", option="managed")
    state = post(client, "/api/rollout").json()
    assert ("StatefulSet", "queue") not in objects(state)


@pytest.mark.parametrize(
    "kind,needle",
    [("replicas", "replicas: 5"), ("image", "podinfo:6.9.2"), ("access", "secrets")],
)
def test_a_hand_change_is_seen_and_put_back_from_git(client, kind, needle):
    before = post(client, "/api/rollout").json()
    state = post(client, "/api/change", kind=kind).json()
    event = state["cluster"]["drift"]
    assert needle in "".join(line for line in event["hand_diff"].splitlines(True) if line.startswith("+"))
    assert needle in "".join(line for line in event["restore_diff"].splitlines(True) if line.startswith("-"))
    assert event["commit"] == before["cluster"]["commit"]
    assert objects(state) == objects(before)


def test_nothing_to_change_before_a_rollout(client):
    response = post(client, "/api/change", kind="replicas")
    assert response.status_code == 409 and "Roll it out" in response.json()["detail"]


def test_a_wildcard_blocks_the_rollout(client):
    post(client, "/api/choose", part="access", option="wildcard")
    assert post(client, "/api/rollout").status_code == 409


def test_two_visitors_do_not_see_each_other(app):
    one, two = TestClient(app), TestClient(app)
    post(one, "/api/choose", part="queue", option="nats")
    post(one, "/api/rollout")
    state = two.get("/api/state").json()
    assert state["choice"]["queue"] == "managed" and state["cluster"]["objects"] == []


def test_reset_brings_back_the_first_visit(client):
    first = client.get("/api/state").json()
    post(client, "/api/choose", part="signin", option="cognito")
    post(client, "/api/choose", part="signin", option="keycloak")
    post(client, "/api/rollout")
    assert post(client, "/api/reset").json() == first


def test_only_listed_choices_are_taken(client):
    assert post(client, "/api/choose", part="queue", option="kafka").status_code == 422
    assert post(client, "/api/choose", part="cluster", option="x").status_code == 422
    assert post(client, "/api/change", kind="rm -rf").status_code == 422
    assert client.post("/api/choose", content="x" * 100_000).status_code in (413, 422)


def test_no_null_in_visible_state(client):
    assert "None" not in str(client.post("/api/rollout").json()["cluster"]["commit"])


def test_only_the_newest_visitors_are_kept(app, monkeypatch):
    monkeypatch.setattr("cloudmove.app.MAX_VISITORS", 2)
    first = TestClient(app)
    post(first, "/api/rollout")
    for _ in range(2):
        post(TestClient(app), "/api/rollout")
    assert first.get("/api/state").json()["cluster"]["objects"] == []
