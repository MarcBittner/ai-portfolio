import json
import subprocess
import time

import pytest
import yaml
from fastapi.testclient import TestClient

from stackrescue import samples
from stackrescue.main import app

client = TestClient(app)
JSON = {"Content-Type": "application/json"}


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


def test_broken_unicode_and_wrong_shapes_get_a_plain_answer():
    s = samples.load("parcel-map")
    raw = json.dumps({"events": s["events"].replace("python3.7", "\\ud800")})
    r = client.post("/api/analyse", content=raw, headers=JSON)
    assert r.status_code == 200 and r.json()["stack"] == "parcel-map-prod"
    for body in (b'{"events": "\\ud800"}', b"{", b"{}", json.dumps({"events": "[]", "rounds": [{}] * 21}).encode()):
        r = client.post("/api/analyse", content=body, headers=JSON)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str), r.text


@pytest.mark.parametrize("dump", [json.dumps, yaml.safe_dump])
def test_a_stack_at_the_service_limit_of_500_resources_is_answered_in_seconds(dump):
    arn, stack = "arn:aws:cloudformation:eu-west-1:1:stack/s/1", "AWS::CloudFormation::Stack"

    def event(at, logical, kind, status, why=""):
        return {"StackId": arn, "StackName": "s", "LogicalResourceId": logical, "ResourceType": kind, "Timestamp": at,
                "ResourceStatus": status, "ResourceStatusReason": why, "PhysicalResourceId": f"fn-{logical}"}

    names, code = [f"R{i}" for i in range(500)], "AWS::Lambda::Function"
    events = [event(1, "s", stack, "UPDATE_IN_PROGRESS"), *(event(2, n, code, "UPDATE_COMPLETE") for n in names),
              event(3, "s", stack, "UPDATE_ROLLBACK_IN_PROGRESS"),
              *(event(4, n, code, "UPDATE_FAILED", "lt-0c9d8e7f6a5b43210 does not exist" if i % 2 else "Rate exceeded")
                for i, n in enumerate(names)),
              event(5, "s", stack, "UPDATE_ROLLBACK_FAILED")]

    def body(version):
        return dump({"Resources": {n: {"Type": code, "Properties": {
            "Code": version, "Uses": [{"Ref": m} for m in names[max(0, i - 8):i]]}} for i, n in enumerate(names)}})

    problem = {"events": json.dumps(events[::-1]), "templates": {"s": {"before": body("a"), "attempted": body("b")}},
               "rounds": [{"skip": names[1::2], "done": names[::2]}]}
    start = time.monotonic()
    r = client.post("/api/analyse", json=problem).json()
    assert r["state"] == "UPDATE_ROLLBACK_COMPLETE" and r["after"]["patches"][0]["text"]
    assert time.monotonic() - start < 10


@pytest.mark.parametrize("state,build,runs,ends", [
    ("UPDATE_ROLLBACK_COMPLETE", 0, False, False), ("UPDATE_ROLLBACK_FAILED", 1, False, False),
    ("UPDATE_ROLLBACK_FAILED", 0, True, True),
])
def test_runbook_stops_when_the_stack_moved_on_or_the_repair_is_missing(tmp_path, state, build, runs, ends):
    log, fake = tmp_path / "log", tmp_path / "aws"
    fake.write_text(f'#!/bin/sh\necho "$*" >> {log}\ncase "$*" in *describe-stacks*) echo {state};; '
                    f"*head-object*) exit {build};; esac\n")
    fake.chmod(0o755)
    s = samples.load("parcel-map")
    script = client.post("/api/analyse", json={"events": s["events"], "templates": s["templates"]}).json()["runbook"]
    done = subprocess.run(["bash", "-c", script], check=False, capture_output=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin"})
    calls = log.read_text()
    assert ("continue-update-rollback" in calls) is runs
    assert (calls.count("detect-stack-drift") == 3) is ends and (done.returncode == 0) is ends
