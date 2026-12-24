import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from longrun import __main__ as cli
from longrun.main import MAX_BODY, SAMPLE, app

client = TestClient(app)


def post(**changes):
    return client.post("/api/check", json=SAMPLE | changes)


def test_health_and_sample():
    assert client.get("/health").status_code == 200
    assert client.get("/api/sample").json() == SAMPLE
    assert "<title>" in client.get("/").text


def test_two_visitors_do_not_see_each_other():
    calm = {"merged": SAMPLE["running"]}
    with ThreadPoolExecutor(8) as pool:
        levels = list(pool.map(lambda i: post(**(calm if i % 2 else {})).json()["verdict"]["level"], range(16)))
    assert levels == ["stop", "go"] * 8


def test_bad_input_is_a_422_with_a_reason():
    assert "HCL" in post(merged="job {").json()["error"]
    for body in (b"", b"[]", b'{"running": 1}', b"[" * 5000):
        answer = client.post("/api/check", content=body)
        assert answer.status_code == 422 and answer.json()["error"]
    assert client.post("/api/check", content=b" " * (MAX_BODY + 1)).status_code == 413


@pytest.mark.parametrize("cluster", [
    "a: &a [1]\nb: *a", "now: 2026-03-12 16:10\nnodes: 7", "now: 2026-13-45", "x: 2026-99-99", "[" * 3000, "\x00",
    SAMPLE["cluster"].replace("16:10", "16:10:00+01:00"),
    "now: 9999-12-31 23:59\nnodes: [{name: a, datacenter: b, cpu: 1, memory: 1}]"])
def test_odd_cluster_files_never_crash(cluster):
    assert post(cluster=cluster).status_code == 422


@pytest.mark.parametrize("ship_at", ["soon", "2026-03-12T10:00", "2027-01-01T00:00", "2026-03-12T17:00+00:00"])
def test_odd_ship_times(ship_at):
    assert post(ship_at=ship_at).status_code == 422


def test_a_large_file_is_answered_in_time():
    padding = "\n".join(f'      env_{i} = "value {i}"' for i in range(1500))
    start = time.time()
    assert post(merged=SAMPLE["merged"].replace("      env {", "      env {\n" + padding)).status_code == 200
    assert time.time() - start < 10


def test_evidence_is_complete():
    table = client.get("/api/evidence").json()
    assert len(table["plans"]) > 40 and all(row["same"] for row in table["plans"])


def test_exit_codes_for_a_pipeline(tmp_path, capsys):
    paths = {}
    for name, text in SAMPLE.items():
        paths[name] = tmp_path / name
        paths[name].write_text(text)
    assert cli.main([str(paths[k]) for k in ("running", "merged", "cluster")]) == 2
    assert "Do not ship this merge" in capsys.readouterr().out
    fixed = tmp_path / "fixed"
    fixed.write_text(post().json()["fix"]["text"])
    assert cli.main([str(paths["running"]), str(fixed), str(paths["cluster"])]) == 1
    assert "Instead: Save first, then ship" in capsys.readouterr().out
    assert cli.main([str(paths["running"]), str(paths["running"]), str(paths["cluster"])]) == 0
    assert cli.main([str(tmp_path / "none"), str(fixed), str(paths["cluster"])]) == 3
