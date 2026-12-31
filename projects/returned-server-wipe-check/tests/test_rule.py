"""The hard rule: a server is ready to rent only if every block of every disk reads back empty."""

import shutil
import subprocess

from conftest import clean

from wipecheck import disks, fault


def test_shim_drops_writes_to_worn_blocks_and_shred_still_reports_success(tmp_path):
    disk = tmp_path / "disk.img"
    disk.write_bytes(b"A" * disks.BLOCK * 8)
    done = subprocess.run(
        [shutil.which("shred"), "-n", "1", "-z", "-x", str(disk)],
        env=fault.env_for(disk, [2, 5]), capture_output=True, check=False,
    )
    assert done.returncode == 0, done.stderr
    data = disk.read_bytes()
    blocks = [data[i * disks.BLOCK:(i + 1) * disks.BLOCK] for i in range(8)]
    assert [i for i, b in enumerate(blocks) if b != bytes(disks.BLOCK)] == [2, 5]
    assert blocks[2] == b"A" * disks.BLOCK


def test_worn_disk_keeps_the_server_back_and_names_disk_and_reason(client):
    state = clean(client, "s2")
    verdict = state["run"]["verdict"]
    assert verdict["ready"] is False
    assert verdict["disk"] == 2
    assert str(len(disks.WORN_BLOCKS)) in verdict["reason"]
    assert state["run"]["steps"][-1]["status"] == "not run"


def test_without_reading_back_the_worn_disk_goes_through_and_old_lines_are_shown(client):
    state = clean(client, "s2", read_back=False)
    assert state["run"]["verdict"]["ready"] is True
    left = state["run"]["left_behind"]
    assert left["disk"] == 2 and left["lines"] > 0
    assert any("patient" in line for line in left["samples"])
    assert not any("read back" in s["title"].lower() for s in state["run"]["steps"])


def test_healthy_servers_are_ready_and_nothing_is_left(client):
    for server in ("s1", "s3"):
        for read_back in (True, False):
            state = clean(client, server, read_back)
            assert state["run"]["verdict"]["ready"] is True
            assert state["run"]["left_behind"]["lines"] == 0


def test_replacing_the_worn_disk_lets_the_server_pass(client):
    clean(client, "s2")
    assert client.post("/api/replace", json={"server": "s2"}).status_code == 200
    state = clean(client, "s2")
    assert state["run"]["verdict"]["ready"] is True
    assert state["run"]["left_behind"]["lines"] == 0


def test_only_the_worn_disk_can_be_replaced(client):
    assert client.post("/api/replace", json={"server": "s1"}).status_code == 409
    client.post("/api/replace", json={"server": "s2"})
    assert client.post("/api/replace", json={"server": "s2"}).status_code == 409


def test_hardware_that_differs_from_its_record_keeps_the_server_back(client, app):
    client.post("/api/run", json={"server": "s1", "read_back": True})
    folder = next(app.state.root.iterdir())
    (folder / "s1" / "disk1.label").write_text("SN-SOMEOTHER\n")
    state = client.get("/api/state").json()
    while not state["run"]["done"]:
        state = client.post("/api/run/step").json()
    assert state["run"]["verdict"]["ready"] is False
    assert "SN-SOMEOTHER" in state["run"]["verdict"]["reason"]


def test_a_wipe_that_reports_an_error_keeps_the_server_back(client, monkeypatch):
    real = subprocess.run
    monkeypatch.setattr(
        "wipecheck.run.subprocess.run",
        lambda args, **kw: subprocess.CompletedProcess(args, 1) if "shred" in args[0] else real(args, **kw),
    )
    state = clean(client, "s1")
    assert state["run"]["verdict"]["ready"] is False
    assert state["run"]["verdict"]["disk"] == 1
