from fastapi.testclient import TestClient

from enable import core
from enable.app import app

client = TestClient(app)


def probe(board: str) -> str:
    return "\n".join(d["modalias"] for d in core.BOARDS[board]["devices"])


def run(board="robot", release="noble-ga", applied=(), deferred=(), lab=False):
    return core.assess(board, release, probe(board), set(applied), set(deferred), lab)


def states(result):
    return {d["name"]: d["state"] for d in result["devices"]}


def test_matcher_follows_the_alias_globs():
    hit = "pci:v00001DCAd0000A040sv00001DCAsd00000002bc03sc02i00"
    miss = "pci:v00001DCAd0000FFFFsv00000000sd00000000bc03sc00i00"
    assert core.match("noble-ga", [hit, miss]) == {hit: "calder_gpu", miss: None}


def test_every_way_a_device_can_be_missing():
    assert states(run()) == {
        "2.5 GbE network port": "ready",
        "Display controller": "backport",
        "CAN FD motor bus": "backport",
        "Neural processing unit": "backport",
        "Camera image processor": "licence",
    }


def test_newer_kernel_needs_fewer_backports():
    assert states(run(release="noble-hwe"))["CAN FD motor bus"] == "ready"


def test_missing_firmware_is_not_ready():
    assert states(run("server"))["Compute GPU"] == "firmware"


def test_dkms_package_only_for_compatible_licences():
    dev = {"modalias": "of:x", "vendor": {"module": "m", "version": "1", "licence": "GPL-2.0-only"}}
    assert core.classify("noble-ga", dev, None)["state"] == "package"
    dev["vendor"]["licence"] = "Proprietary"
    assert core.classify("noble-ga", dev, None)["state"] == "licence"


def test_gate_turns_go_after_every_blocker_is_handled():
    first = run("server", lab=True)
    assert not first["gate"]["go"]
    todo = [d["modalias"] for d in first["devices"] if d["state"] != "ready"]
    second = run("server", applied=todo, lab=True)
    slow = [d["modalias"] for d in second["devices"] if d["result"] == "fail"]
    assert len(slow) == 1 and not second["gate"]["go"]
    assert run("server", applied=todo + [f"tune:{slow[0]}"], lab=True)["gate"]["go"]


def test_slow_throughput_blocks_until_tuned():
    result = run("server", release="noble-hwe", lab=True)
    assert result["gate"]["blockers"] == ["RDMA adapter: 171 Gbit/s misses target 180"]


def test_robot_go_needs_the_proprietary_driver_deferred():
    first = run(lab=True)
    todo = [d["modalias"] for d in first["devices"] if d["state"] in ("backport", "firmware", "package")]
    assert not run(applied=todo, lab=True)["gate"]["go"]
    camera = next(d["modalias"] for d in first["devices"] if d["state"] == "licence")
    assert run(applied=todo, deferred=[camera], lab=True)["gate"]["go"]


def test_files_name_the_patches_and_image():
    files = run()["files"]
    assert files["debian/patches/series"].startswith("0001-drm-calder-add-display-engine")
    assert "ubuntu-core" in files["image/core.yaml"]


def test_a_backport_also_brings_its_missing_firmware():
    assert "calder/gpu_gsc.bin" in run()["files"]["image/core.yaml"]


def test_unknown_hardware_blocks():
    result = core.assess("robot", "noble-ga", "pci:v0000FFFF", set(), set(), True)
    assert states(result) == {"Unknown device": "unsupported"}
    assert not result["gate"]["go"]


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    body = {"board": "desktop", "release": "noble-ga", "probe": probe("desktop")}
    assert client.post("/api/check", json=body).json()["devices"]
    assert client.post("/api/check", json=body | {"board": "nope"}).status_code == 422
