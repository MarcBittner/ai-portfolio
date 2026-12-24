import pytest
from fastapi.testclient import TestClient

from patchday.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_health_page_and_sample():
    assert client.get("/health").status_code == 200
    assert "Patch day" in client.get("/").text
    r = client.get("/api/sample")
    assert r.headers["cache-control"] == "no-store" and len(r.json()["report"]["problems"]) == 3


def test_unknown_page_leads_home():
    r = client.get("/nothing-here", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/"
    assert client.get("/api/nothing").status_code == 404


def test_visitors_share_nothing(files):
    assert client.post("/api/change", json={**files, "fix": "retire"}).status_code == 200
    assert client.get("/api/sample").json()["files"] == files


@pytest.mark.parametrize("key,old,new,words", [
    ("release", None, "", "empty"), ("release", None, "a: [", "not valid YAML"), ("release", None, "- 1", "named fields"),
    ("release", "share: 0.10", "share: 0.30", "add up to 1.20"), ("release", "maxMinutes: 45", "maxMinutes: soon", "must be a number"),
    ("release", "live: 2026-03-11 14:00", "live: tomorrow", "must look like"), ("release", "23400, ", "", "24 values"),
    ("release", "hours: 36", "hours: 100000", "from 6 to 96"), ("release", "players: 20", "players: 0", "from 1 to"),
    ("release", "maxMinutes: 45", "maxMinutes: nan", "must be"), ("release", None, "x" * 70_000, "The limit is 60,000"),
    ("release", None, "[" * 9000, "nested too deeply"), ("release", None, "a: &x 1\nb: *x", "aliases"),
    ("fleets", 'build: "4.2.0"', 'build: "9"', "no Fleet for build 4.2.0"), ("fleets", "cpu: 500m", "cpu: lots", "not a CPU request"),
    ("fleets", "memory: 900Mi", "memory: 0Mi", "not a memory request"), ("fleets", None, "kind: Pod", "no Fleet"),
    ("cluster", None, "resource {", "not valid Terraform"), ("cluster", None, "locals { a = 1 }", "node_pool"),
    ("cluster", "Standard_F16s_v2", "Standard_NC24", "only D, E and F"), ("cluster", "max_count             = 48", "max_count = var.n", "must be a number"),
    ("cluster", '"02:00"', '"2am"', "must look like"),
])
def test_bad_input_is_explained(files, key, old, new, words):
    text = new if old is None else files[key].replace(old, new)
    assert text != files[key]
    r = client.post("/api/check", json={**files, key: text})
    assert r.status_code == 422, r.text
    assert words in r.json()["error"]


def test_servers_bigger_than_a_node(files):
    r = client.post("/api/check", json={**files, "fleets": files["fleets"].replace("cpu: 500m", "cpu: 30")})
    assert r.status_code == 200 and r.json()["report"]["summary"]["per_node"] == 0


def test_too_large(files):
    assert client.post("/api/check", json={**files, "fleets": "x" * 400_000}).status_code == 413
