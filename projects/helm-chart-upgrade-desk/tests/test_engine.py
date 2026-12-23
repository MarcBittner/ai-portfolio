import pytest
import yaml
from fastapi.testclient import TestClient

from upgradedesk import engine
from upgradedesk.app import app

client = TestClient(app)


def check(name, env, values=None, gke="1.30", planned=()):
    return engine.preflight(name, env, values or engine.default_values(name, env), gke, planned)


def codes(report, level=None):
    return {f["code"] for f in report["findings"] if level in (None, f["level"])}


def test_renamed_keys_block_and_moving_them_clears_the_broker():
    before = check("message-broker", "prod")
    assert codes(before, "block") == {"value-ignored", "immutable"}
    assert "200Gi" in str(before["changes"]) and "8Gi" in str(before["changes"])
    moved = engine.move_ignored_values("message-broker", engine.default_values("message-broker", "prod"))
    assert yaml.safe_load(moved)["primary"]["persistence"] == {"size": "200Gi", "storageClass": "premium-rwo"}
    after = check("message-broker", "prod", moved)
    assert after["blockers"] == 0
    assert codes(after, "warn") == {"live-api-removed", "stepping"}


def test_immutable_field_needs_a_planned_orphan_delete():
    assert codes(check("log-search", "prod"), "block") == {"immutable"}
    planned = check("log-search", "prod", planned=("immutable",))
    assert planned["blockers"] == 0 and codes(planned, "planned") == {"immutable"}
    assert "--cascade=orphan" in engine.runbook(planned)


def test_changed_default_is_a_warning_until_pinned():
    values = engine.default_values("session-cache", "prod")
    assert "args-changed" in codes(check("session-cache", "prod"))
    assert "args-changed" not in codes(check("session-cache", "prod", values + "evictionPolicy: noeviction\n"))


def test_removed_api_depends_on_the_cluster_version(monkeypatch):
    assert "live-api-removed" not in codes(check("message-broker", "dev", gke="1.24"))
    assert "live-api-removed" in codes(check("message-broker", "dev", gke="1.27"))
    monkeypatch.setitem(engine.REMOVED, ("apps/v1", "Deployment"), ("1.29", "apps/v2"))
    assert "api-removed" in codes(check("session-cache", "dev"), "block")


@pytest.mark.parametrize("text", ["a: [", "- 1\n", "a: &x 1\nb: *x\n", "replicaCount: {{"])
def test_bad_values_are_refused(text):
    with pytest.raises(engine.InputError):
        check("message-broker", "dev", text)


def test_promotion_needs_order_and_clean_environments():
    values = {e: engine.default_values("session-cache", e) for e in engine.ENVS}
    body = {"app": "session-cache", "env": "prod", "values": values, "synced": []}
    assert client.post("/api/sync", json=body).status_code == 409
    broker = {e: engine.default_values("message-broker", e) for e in engine.ENVS}
    blocked = client.post("/api/sync", json={"app": "message-broker", "env": "dev", "values": broker})
    assert blocked.status_code == 409 and "blocker" in blocked.json()["detail"]
    done = client.post("/api/sync", json={**body, "synced": ["dev", "staging"]})
    assert done.status_code == 200
    assert yaml.safe_load(done.json()["application"])["spec"]["source"]["targetRevision"] == "19.0.0"


def test_api_surface():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Helm chart upgrade desk" in client.get("/").text
    assert len(client.get("/api/apps").json()["apps"]) == 3
    bad = client.post("/api/preflight", json={"app": "nope", "env": "dev", "values": ""})
    assert bad.status_code == 422
