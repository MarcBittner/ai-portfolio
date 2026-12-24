import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from conftest import SAMPLE, edit
from fastapi.testclient import TestClient

import backuppath
from backuppath.__main__ import main
from backuppath.main import app

client = TestClient(app)


def post(path, files, window="w2"):
    return client.post(path, json={"files": files, "window": window})


def test_guided_path(files):
    files = client.get("/api/sample").json()["files"]
    first = post("/api/rehearse", files).json()
    assert [w["status"] for w in first["windows"]] == ["go", "nogo", "nogo", "nogo"]
    assert "cuts 1 service and opens 1 path" in first["windows"][1]["headline"]
    assert post("/api/runbook", files).status_code == 409
    fixed = post("/api/repair", files).json()
    assert len(fixed["fixes"]) == 4 and fixed["after"][1]["status"] == "go"
    book = post("/api/runbook", fixed["files"])
    assert book.status_code == 200 and "stub-router" in book.json()["text"]


@pytest.mark.parametrize(
    ("change", "say"),
    [
        (("ce-a1.cfg", "ip address 10.1.10.2 255.255.255.0", "ip address 10.1.10.2 255.255.255.x"), "ce-a1.cfg line"),
        (("cabling.yaml", "stor-a -- acc-a1:10GE1/0/2", "stor-a -- acc-a1:10GE9/9/9"), "10GE9/9/9"),
        (("services.yaml", "from: stor-a", "from: nobody"), "nobody"),
        (("windows.yaml", '"22:00"', '"25:99"'), "25:99"),
        (("windows.yaml", "[ce-a1]", "[ce-z9]"), "ce-z9"),
        (("services.yaml", "services:", "services: ["), "not valid YAML"),
        (("services.yaml", "services:", "x: &a [1]\ny: *a\nservices:"), "aliases"),
        (("services.yaml", "services:", "x: " + "[" * 100 + "]" * 100 + "\nservices:"), "nested"),
    ],
)
def test_wrong_input_gets_a_plain_answer(files, change, say):
    r = post("/api/rehearse", edit(files, *change))
    assert r.status_code == 422 and say in r.json()["error"]


@pytest.mark.parametrize("body", [b"", b"[]", b"{", b'{"files": 3}', b'{"files": {}}', b"[" * 5000, b'{"files": {"a": 1}}'])
def test_broken_requests_are_422(body):
    assert client.post("/api/rehearse", content=body).status_code == 422


def test_large_requests_are_refused(files):
    assert client.post("/api/rehearse", content=b"x" * 1_000_000).status_code == 413
    assert post("/api/rehearse", {**files, "big.cfg": "sysname big\n" + "#\n" * 250_000}).status_code == 422
    assert post("/api/rehearse", {**files, "big.cfg": "sysname " + "{" * 5000}).status_code == 422


def test_unknown_window(files):
    assert post("/api/repair", files, "nope").status_code == 422


def test_visitors_do_not_see_each_others_changes(files):
    mine = post("/api/repair", files).json()["files"]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda i: post("/api/rehearse", mine if i % 2 else files).json(), range(16)))
    assert [g["windows"][1]["status"] for g in got] == ["nogo", "go"] * 8


def test_pipeline_exit_code(files, tmp_path, capsys):
    assert main([str(SAMPLE)]) == 1
    assert "ce-a2.cfg:74" in capsys.readouterr().out
    for n, t in files.items():
        (tmp_path / n).write_text(t)
    (tmp_path / "windows.yaml").write_text(json.dumps({"windows": [{"id": "a", "start": "22:00", "minutes": 30, "down": ["ce-a2"]}]}))
    assert main([str(tmp_path)]) == 0


def test_the_server_makes_no_file_a_shared_cache_could_keep():
    # Downloads are built in the browser. An address with one of these endings would need Cache-Control: private, no-store.
    endings = (".csv", ".xlsx", ".pdf", ".zip", ".png")
    static = Path(backuppath.__file__).parent / "static"
    assert not [r.path for r in app.routes if r.path.endswith(endings)]
    assert not [f for f in static.rglob("*") if f.name.endswith(endings)]
