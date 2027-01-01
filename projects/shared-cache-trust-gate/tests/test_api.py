import copy
import shutil

import pytest
from fastapi.testclient import TestClient

from cachegate import main as service
from cachegate.__main__ import main as cli
from cachegate.gate import SAMPLE

client = TestClient(service.app)


@pytest.fixture(scope="module")
def sample():
    return client.get("/api/sample").json()


def test_the_guided_path_over_http(sample):
    quick = client.post("/api/ordinary", json=sample).json()["targets"]
    assert sum(t["cached"] for t in quick) == 6 and all(t["served"]["status"] == "ok" for t in quick)

    body = copy.deepcopy(sample)
    first = client.post("/api/check", json=body).json()
    assert first["hidden_failures"] == ["gateway_test"]
    add = {t["name"]: t["add"] for t in first["targets"] if t["add"]}
    assert add == {
        "route_table": [["inputs", "routes/"]], "gateway_test": [["inputs", "config/limits.json"]],
        "edge_bundle": [["env", "REGION"]],
    }
    body["change"]["files"]["BUILD"] = client.post(
        "/api/declare", json={"build": body["change"]["files"]["BUILD"], "add": add}
    ).json()["build"]
    second = client.post("/api/check", json=body).json()
    assert second["hidden_failures"] == [] and second["counts"]["failed"] == 1

    body["change"]["files"]["config/limits.json"] = sample["main"]["files"]["config/limits.json"]
    third = client.post("/api/check", json=body).json()
    assert third["safe_to_merge"] and third["counts"]["share"] == 6 and third["counts"]["unstable"] == 1


def test_bad_requests_are_answered_in_words(sample):
    def post(change, **more):
        return client.post("/api/check", json={"main": sample["main"], "change": change, **more})

    for change, says in [
        ({"files": {}}, "no file named BUILD"),
        ({"files": {"BUILD": "import os"}}, "only action"),
        ({"files": {"../x": ""}}, "plain path"),
        ({"files": {"/etc/x": ""}}, "plain path"),
        ({"files": {"a": "", "a/b": ""}}, "also a file"),
        ({"files": {f"f{i}": "" for i in range(61)}}, "60"),
        ({"files": {"x": "é" * 130_000}}, "larger than 256 kB"),
        ({"files": "x"}, "cannot be read"),
        ({"files": {"BUILD": "action(name='a', run='a', outputs=['a'])", "a": ""}}, "source file"),
    ]:
        got = post(change)
        assert got.status_code == 422 and says in got.json()["detail"], got.text
    lone = b'{"main":{"files":{}},"change":{"files":{"x":"\\ud800"}}}'
    assert client.post("/api/check", content=lone, headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/check", content=b"x" * 700_001).status_code == 413
    assert client.post("/api/check", content=iter([b"{}"])).status_code == 411


def test_a_full_house_says_so_and_recovers(sample):
    held = [service.IN_LINE.acquire(blocking=False) for _ in range(3)]
    assert all(held)
    try:
        assert client.post("/api/ordinary", json=sample).status_code == 429
    finally:
        for _ in held:
            service.IN_LINE.release()
    assert client.post("/api/ordinary", json=sample).status_code == 200


def test_the_command_line_fails_the_pipeline_on_a_hidden_failure(capsys, tmp_path):
    main, change = str(SAMPLE / "main"), str(SAMPLE / "change")
    region = ["--main-env", "REGION=us-east", "--env", "REGION=us-east"]
    assert cli([main, change, *region]) == 1
    out = capsys.readouterr().out
    assert 'fix: add "config/limits.json" to inputs' in out and "WRONG IN CACHE  gateway_test" in out
    checkout = tmp_path / "checkout"
    shutil.copytree(main, checkout)
    (checkout / ".git").mkdir()
    (checkout / ".git" / "index").write_bytes(b"\xff\x00")
    assert cli([main, str(checkout), *region]) == 0
    assert cli([main, str(tmp_path)]) == 2
    assert cli([main, str(tmp_path / "none")]) == 2
