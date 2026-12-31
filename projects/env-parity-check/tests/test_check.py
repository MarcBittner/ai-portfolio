import re

import pytest
from fastapi.testclient import TestClient

from parity.api import app
from parity.check import check
from parity.inputs import InputError, parse
from parity.sample import sample

client = TestClient(app)


def blocking(result):
    return {f["key"] for f in result["findings"] if f["level"] == "block"}


def repaired():
    texts = sample()
    p = texts["prod"].replace('node_version          = "18"', 'node_version          = "20"').replace("backup_retention_days = 3", "backup_retention_days = 7")
    p = p.replace('"example-not-a-real-password"', '"arn:aws:secretsmanager:us-east-1:111122223333:secret:prod/db"')
    p = p.replace("env_vars = {\n", 'env_vars = {\n    PUSH_QUEUE = "prod-push"\n').replace("feature_flags = {\n", "feature_flags = {\n    photo_replies = true\n")
    texts["prod"] = p
    return texts


def test_sample_is_blocked_for_each_planted_mistake():
    r = check(sample())
    assert r["verdict"] == "block"
    assert blocking(r) == {"node_version", "backup_retention_days", "database_password", "env_vars.PUSH_QUEUE", "feature_flags.photo_replies"}
    assert r["release"] == {"from": "v2.13.3", "to": "v2.14.0"}


def test_repaired_sample_can_go_and_destructive_migration_stops_it():
    assert check(repaired())["verdict"] == "ready"
    r = check(repaired(), migration="destructive")
    assert r["verdict"] == "block" and "database migration" in blocking(r)
    assert any("Restore the database" in s for s in r["rollback"])


def test_written_secret_is_never_echoed():
    r = client.post("/api/check", json=sample())
    assert r.status_code == 200 and "example-not-a-real-password" not in r.text


def test_missing_safety_setting_blocks():
    texts = repaired()
    for env in texts:
        texts[env] = re.sub(r"\n\s*multi_az\s*=.*", "", texts[env])
    assert "multi_az" in blocking(check(texts))


def test_rollback_follows_the_platform():
    assert any("aws ecs update-service" in s for s in check(sample(), "ecs")["rollback"])
    assert any("argocd app sync" in s for s in check(sample(), "eks")["rollback"])


def test_parser_reads_maps_lists_and_comments():
    got = parse('inputs = {\n # c\n a = "x#y" // c\n m = { b = 1, c = true }\n l = [\n "s1",\n "s2",\n ]\n}', "dev")
    assert got == {"a": "x#y", "m.b": "1", "m.c": "true", "l": "[s1, s2]"}


@pytest.mark.parametrize("text", ['a = "open', "a = {", "a b", "", "a = [ {", "a = [", "}", "a =", "x = " + "{ y = " * 50])
def test_broken_inputs_name_the_environment(text):
    with pytest.raises(InputError, match="^prod: "):
        parse(text, "prod")


def test_errors_have_one_form():
    for body in (b"not json", b"[]", b"{}", b'{"dev": 3}'):
        r = client.post("/api/check", content=body)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str), body
    assert client.post("/api/check", json={**sample(), "platform": "x"}).status_code == 422
    assert client.post("/api/check", content=b"x" * 100_001).status_code == 413
    assert "Made-up data" in client.get("/").text
