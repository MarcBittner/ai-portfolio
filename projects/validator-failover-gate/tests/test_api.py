import json
import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from failovergate.main import app

client = TestClient(app)


@pytest.fixture
def cut_off():
    return client.get("/api/incidents/cut-off").json()


def test_guided_path(cut_off):
    d = client.post("/api/decide", json=cut_off).json()
    assert (d["verdict"], d["headline"]) == ("stop", "Do not start the standby")
    assert client.post("/api/script", json=cut_off).status_code == 409
    b = client.post("/api/act/close_renewals", json=cut_off).json()
    d = client.post("/api/decide", json=b).json()
    assert (d["headline"], d["next"][0]["label"]) == ("Not before 03:19:22", "Go to 03:19:22")
    b = client.post("/api/act/jump", json=b).json()
    assert client.post("/api/decide", json=b).json()["headline"] == "Start the standby, from block 4,121,025"
    assert client.post("/api/script", json=b).text.startswith("#!/usr/bin/env bash")
    # Nothing is kept on the server, so the next visitor starts from the untouched sample.
    assert client.get("/api/incidents/cut-off").json()["now"] == "2026-03-12T03:14:30Z"


def test_every_offered_step_works():
    for i in client.get("/api/incidents").json():
        b = client.get(f"/api/incidents/{i['case']}").json()
        for n in client.post("/api/decide", json=b).json()["next"]:
            assert client.post(f"/api/act/{n['action']}", json=b).status_code == 200


def test_refusals(cut_off):
    assert client.get("/api/incidents/nope").status_code == 404
    assert client.post("/api/act/read_disk", json=cut_off).status_code == 409
    assert client.post("/api/act/explode", json=cut_off).status_code == 409
    assert client.post("/api/decide", json={**cut_off, "now": "yesterday"}).status_code == 422
    assert client.post("/api/decide", json={**cut_off, "validator": "$(id)"}).status_code == 422
    assert client.post("/api/decide", json={"now": 1}).status_code == 422
    assert client.post("/api/decide", content=b"x" * 400_000).status_code == 413
    broken = {**cut_off, "artefacts": {**cut_off["artefacts"], "metrics": {"captured_at": cut_off["now"], "text": "x"}}}
    r = client.post("/api/rehearse", json=broken)
    assert r.status_code == 422 and "metrics" in r.json()["detail"]
    assert client.post("/api/act/minute", json=broken).status_code == 409


def test_missing_parts_are_refusals_not_crashes(cut_off):
    kube = {**cut_off["artefacts"]["kube"]}
    kube["text"] = kube["text"].replace('"Ready"', '"DiskPressure"')
    r = client.post("/api/decide", json={**cut_off, "artefacts": {**cut_off["artefacts"], "kube": kube}})
    assert r.json()["problems"]["kube"] == "field 'Ready' is missing"
    empty = {"captured_at": cut_off["now"], "text": '{"InstanceStatuses": []}'}
    assert client.post("/api/act/stop_host", json={**cut_off, "artefacts": {**cut_off["artefacts"], "host": empty}}).status_code == 409


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Validator failover gate" in client.get("/").text


def test_a_restart_keeps_the_sample_chip_key():
    # The browser holds a policy from before the restart; a report signed after it must still match.
    out = subprocess.run([sys.executable, "-c", "from failovergate import samples as s; print(s.incident('host-gone')['artefacts']['policy']['text'])"],
                         capture_output=True, text=True, check=True, env={**os.environ, "PYTHONPATH": "src"}).stdout
    assert json.loads(out) == json.loads(client.get("/api/incidents/host-gone").json()["artefacts"]["policy"]["text"])


def test_steps_act_on_the_host_that_held_the_key(cut_off):
    host = json.loads(cut_off["artefacts"]["host"]["text"])
    other = {"InstanceId": "i-0other", "InstanceState": {"Name": "running"}, "SystemStatus": {"Status": "ok"}}
    host["InstanceStatuses"][0]["SystemStatus"]["Status"] = "ok"
    host["InstanceStatuses"].insert(0, other)
    cut_off["artefacts"]["host"]["text"] = json.dumps(host)
    b = client.post("/api/act/stop_host", json=cut_off).json()
    b = client.post("/api/act/minute", json=b).json()
    states = [i["InstanceState"]["Name"] for i in json.loads(b["artefacts"]["host"]["text"])["InstanceStatuses"]]
    assert states == ["running", "stopped"]
    assert client.post("/api/decide", json=b).json()["verdict"] == "go"


@pytest.mark.parametrize("change, words", [
    ({"now": "yesterday"}, "2026-03-12T03:14:30Z"), ({"validator": "x" * 101}, "validator is longer than 100 characters"),
    ({"artefacts": {"kube": {"captured_at": "2026-03-12T03:14:30Z", "text": "x" * 100_001}}}, "text is longer than 100,000 characters"),
    ({"artefacts": {"kube": None}}, "artefacts.kube"), ({"extra": 1}, "extra")])
def test_refusals_are_in_plain_words(cut_off, change, words):
    r = client.post("/api/decide", json={**cut_off, **change})
    assert r.status_code == 422 and words in r.json()["detail"]
