import datetime as dt

import pytest
from fastapi.testclient import TestClient

from carryover import fixes, record
from carryover.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_health_and_first_page():
    assert client.get("/health").status_code == 200
    assert "Fargate" in client.get("/").text
    s = client.get("/api/sample")
    assert s.json()["report"]["verdict"] == "stop" and s.headers["cache-control"] == "no-store"


def test_visitors_share_nothing():
    mine = client.get("/api/sample").json()["files"]
    assert client.post("/api/fix", json={**mine, "fix": "imds"}).status_code == 200
    assert client.get("/api/sample").json()["files"] == mine


@pytest.mark.parametrize("key,text,words", [
    ("task", "", "empty"), ("task", "{", "not valid JSON"), ("task", "[]", "containerDefinitions"),
    ("task", '{"containerDefinitions":[{"name":"a"}],"requiresCompatibilities":["EC2"]}', "not marked for Fargate"),
    ("tf", "resource {", "not valid Terraform"), ("tf", 'locals { a = 1 }\n', "no `resource`"),
    ("k8s", "a: [", "not valid YAML"), ("k8s", "just words", "no Kubernetes object"),
    ("k8s", "kind: ConfigMap", "no Deployment"), ("k8s", "a: &x 1\nb: *x\nkind: Pod", "aliases"),
    ("k8s", "kind: Deployment\nspec: 3", "no Deployment"), ("k8s", "x" * 90_000, "The limit is 80,000"),
    ("k8s", "kind: Deployment\nspec: {template: {spec: {containers: [1]}}}", "shape"),
    ("k8s", "[" * 5000, "nested too deeply"), ("task", "[" * 60_000, "nested too deeply"),
])
def test_bad_input_is_explained(files, key, text, words):
    r = client.post("/api/assess", json={**files, key: text})
    assert r.status_code == 422, r.text
    assert words in r.json()["error"]


def test_too_large_and_unknown_fix(files):
    assert client.post("/api/assess", json={**files, "tf": "x" * 500_000}).status_code == 413
    assert client.post("/api/fix", json={**files, "fix": "nope"}).status_code == 422


def test_windows_line_ends_and_tabs(files):
    f = {**files, "k8s": files["k8s"].replace("\n", "\r\n"), "task": files["task"].replace("  ", "\t")}
    assert client.post("/api/assess", json=f).json()["report"]["counts"]["lost"] == 7


def test_record_dates_and_open_items(files):
    r = record.write(files, today=dt.date(2026, 1, 1))
    text = r["markdown"]
    assert r["open"] == 7
    assert "2026-01-31" in text and "2026-04-01" in text
    assert "Do not cut over" in text and "Cluster DNS" not in text
    done = files
    for i in ("sgp", "dns", "probe"):
        done = fixes.apply(done, i)["files"]
    done = fixes.apply_rest(done)["files"]
    text = record.write(done)["markdown"]
    assert "Ready for the cutover review" in text and "\nNone.\n" in text
    assert "AmazonEKSVPCResourceController" in text
