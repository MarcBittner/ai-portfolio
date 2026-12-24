import subprocess

from fastapi.testclient import TestClient

from stackrescue import samples
from stackrescue.main import app

client = TestClient(app)


def test_health_and_samples():
    assert client.get("/health").json()["status"] == "ok"
    assert [s["id"] for s in client.get("/api/samples").json()] == ["parcel-map", "geo-workers", "alert-fanout"]
    assert client.get("/api/samples/../../etc").status_code == 404


def test_visitors_do_not_share_state():
    s = samples.load("geo-workers")
    body = {"events": s["events"], "templates": s["templates"]}
    a = client.post("/api/analyse", json=body | {"rounds": [{"skip": ["WorkerTemplate"], "done": []}]}).json()
    b = client.post("/api/analyse", json=body).json()
    assert len(a["rounds"]) == 1 and b["rounds"] == []


def test_bad_input_is_422_and_too_much_is_413():
    r = client.post("/api/analyse", json={"events": "nope"})
    assert r.status_code == 422 and "JSON" in r.json()["detail"]
    assert client.post("/api/analyse", content=b"x" * 4_000_001).status_code == 413


def test_runbook_is_valid_shell_even_for_hostile_text():
    s = samples.load("parcel-map")
    hostile = s["events"].replace("parcel-map-prod-TilesStack-TileIndexer-4fKq1", "x'\\n; touch pwned; $(id) `id` #")
    script = client.post("/api/analyse", json={"events": hostile}).json()["runbook"]
    assert "touch pwned" in script
    assert subprocess.run(["bash", "-n"], check=False, input=script, text=True, capture_output=True).returncode == 0
    assert not any(line.lstrip().startswith("; touch") for line in script.splitlines())
    r = client.post("/api/analyse", json={"events": s["events"].replace('"TileExporter"', '"x; touch pwned"')})
    assert r.status_code == 422 and "logical ID" in r.json()["detail"]
