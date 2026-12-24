import json
import subprocess
import sys
from pathlib import Path

import pytest
from build import app as pods
from build import node
from fastapi.testclient import TestClient

from patchwindow.main import app

client = TestClient(app)
SAMPLE = Path(__file__).parent.parent / "src/patchwindow/sample.yaml"


def rehearse(objects=None, **change):
    request = client.get("/api/sample").json()["request"] if objects is None else {}
    return client.post("/api/rehearse", json={"objects": objects, "request": {**request, **change}})


def test_health_and_sample():
    assert client.get("/health").status_code == 200
    assert rehearse().json()["verdict"]["level"] == "part"


def test_the_sample_file_comes_back_in_as_an_upload():
    text = client.get("/api/sample.yaml").text
    site = client.post("/api/import", content=text).json()
    assert (site["nodes"], site["pods"]) == (8, 41)  # 22 workload pods, 16 DaemonSet pods, 3 etcd
    r = client.get("/api/sample").json()["request"]
    again = client.post("/api/rehearse", json={"objects": site["objects"], "request": r}).json()
    assert again["safe"] == rehearse().json()["safe"]


def test_two_visitors_do_not_see_each_others_changes():
    fixed = rehearse(ops=[{"op": "repair", "pod": "scada/historian-db-2"}]).json()
    assert "wrk-1" in fixed["safe"] and "wrk-1" not in rehearse().json()["safe"]


@pytest.mark.parametrize("change", [
    {"start": "25:00"}, {"patch_min": 0}, {"ops": [{"op": "scale", "id": "scada/iccp-link"}]}, {"ops": [{"op": "rm"}]},
    {"order": ["nope"]}, {"progress": [{"node": "cp-1", "event": "back", "at": -1}]}, {"agreed": {"a/b": "many"}}])
def test_bad_input_is_a_422_with_a_sentence(change):
    r = rehearse(**change)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_broken_bodies():
    assert client.post("/api/rehearse", content="{").status_code == 422
    assert client.post("/api/rehearse", content="[]").status_code == 422
    assert client.post("/api/rehearse", json={"objects": [3]}).status_code == 422
    assert client.post("/api/import", content=b"\xff\xfe\x00").status_code == 422
    assert client.post("/api/import", content="a" * (3 * 1024 * 1024 + 1)).status_code == 413
    assert client.post("/api/import", content="[" * 100_000).status_code == 422


def test_large_cluster_answers():
    objects = [node(f"n{i}", memory="64Gi") for i in range(40)]
    for i in range(300):
        objects += pods(f"svc{i}", [f"n{i % 40}", f"n{(i * 7 + 3) % 40}", f"n{(i * 11 + 5) % 40}"], memory="512Mi")
    for o in objects[:40]:
        o["status"]["allocatable"]["cpu"] = "32"
    r = rehearse(objects, end="23:00")
    assert r.status_code == 200 and r.json()["placements"] >= 1


def test_command_line_exit_code(tmp_path):
    def cli(*args):
        return subprocess.run([sys.executable, "-m", "patchwindow", *args], capture_output=True, text=True, check=False,
                              cwd=Path(__file__).parent.parent / "src")
    r = cli(str(SAMPLE))
    assert r.returncode == 1 and "historian-db" in r.stdout
    ok = tmp_path / "ok.json"
    ok.write_text(json.dumps({"kind": "List", "items": [node("a"), node("b"), *pods("api", ["a", "b"])]}))
    assert cli(str(ok), "--allow-pause-min", "5").returncode == 0
    (tmp_path / "bad").write_text("nothing")
    assert cli(str(tmp_path / "bad")).returncode == 2
