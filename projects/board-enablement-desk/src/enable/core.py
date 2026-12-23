import json
import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"
NATIVE = Path(__file__).resolve().parents[2] / "native" / "hwmatch.c"

BOARDS = json.loads((DATA / "boards.json").read_text())
RELEASES = json.loads((DATA / "releases.json").read_text())
UPSTREAM = json.loads((DATA / "upstream.json").read_text())

GPL_OK = {"GPL-2.0-only", "GPL-2.0-or-later", "MIT", "BSD-3-Clause"}


@lru_cache(maxsize=1)
def matcher() -> str:
    built = os.environ.get("HWMATCH")
    if built and Path(built).exists():
        return built
    out = str(Path(tempfile.mkdtemp()) / "hwmatch")
    cc = os.environ.get("CC") or shutil.which("cc") or "gcc"
    subprocess.run([cc, "-O2", "-Wall", "-Wextra", "-Werror", "-o", out, str(NATIVE)], check=True)
    return out


def match(release: str, modaliases: list[str]) -> dict[str, str | None]:
    run = subprocess.run(
        [matcher(), str(DATA / f"{release}.alias")],
        input="".join(f"{m}\n" for m in modaliases),
        capture_output=True, text=True, check=True, timeout=10,
    )
    pairs = (line.split("\t") for line in run.stdout.splitlines())
    return {alias: (None if module == "-" else module) for alias, module in pairs}


def known_device(modalias: str) -> dict | None:
    for board in BOARDS.values():
        for dev in board["devices"]:
            if dev["modalias"] == modalias:
                return dev
    return None


def upstream_module(dev: dict, newest: str = "noble-hwe") -> str | None:
    """Module that would drive the device once its patches land, per the mainline table."""
    vendor = dev.get("vendor")
    if vendor:
        return vendor["module"] if vendor["module"] in UPSTREAM else None
    return match(newest, [dev["modalias"]])[dev["modalias"]]


def classify(release: str, dev: dict, module: str | None) -> dict:
    firmware = dev.get("firmware")
    if module:
        if firmware and firmware not in RELEASES[release]["firmware"]:
            return {"state": "firmware", "module": module,
                    "action": f"Add {firmware} to linux-firmware for {RELEASES[release]['series']}"}
        return {"state": "ready", "module": module, "action": ""}
    vendor = dev.get("vendor")
    later = upstream_module(dev)
    if later and later in UPSTREAM:
        action = f"Backport {len(UPSTREAM[later]['patches'])} patches from mainline {UPSTREAM[later]['since']}"
        if firmware and firmware not in RELEASES[release]["firmware"]:
            action += f" and add {firmware}"
        return {"state": "backport", "module": later, "action": action}
    if vendor and vendor["licence"] in GPL_OK:
        return {"state": "package", "module": vendor["module"],
                "action": f"Ship partner driver {vendor['version']} as a DKMS package"}
    if vendor:
        return {"state": "licence", "module": vendor["module"],
                "action": f"Licence is {vendor['licence']}: cannot go in the archive"}
    return {"state": "unsupported", "module": None, "action": "No driver found: ask the partner for one"}


def parse_probe(text: str) -> list[str]:
    seen: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line not in seen:
            seen.append(line)
    return seen


def test_result(dev: dict, state: str, lab: bool) -> str:
    if not lab:
        return "not run"
    if state != "ready":
        return "cannot run"
    value, target = dev["lab"], dev["target"]
    passed = value <= target if dev.get("lower") else value >= target
    return "pass" if passed else "fail"


def assess(board_id: str, release: str, probe: str, applied: set[str], deferred: set[str], lab: bool) -> dict:
    aliases = parse_probe(probe)
    found = match(release, aliases) if aliases else {}
    devices = []
    for alias in aliases:
        dev = known_device(alias) or {"name": "Unknown device", "area": "other", "modalias": alias}
        info = classify(release, dev, found.get(alias))
        done = alias in applied and info["state"] in ("firmware", "backport", "package")
        state = "ready" if done else info["state"]
        entry = {"modalias": alias, "name": dev["name"], "area": dev["area"], "module": info["module"],
                 "state": state, "first_state": info["state"], "action": info["action"],
                 "deferred": alias in deferred, "test": dev.get("test"), "metric": dev.get("metric"),
                 "target": dev.get("target"), "lower": bool(dev.get("lower"))}
        entry["result"] = test_result(dev, state, lab) if dev.get("test") else "no test"
        entry["measured"] = dev.get("lab") if entry["result"] in ("pass", "fail") else None
        if entry["result"] == "fail" and f"tune:{alias}" in applied:
            entry["result"], entry["measured"] = "pass", round(dev["target"] * 1.03, 1)
        elif entry["result"] == "fail":
            entry["action"] = "Profile and tune, then retest (perf, ethtool, IRQ affinity)"
        devices.append(entry)
    return {"devices": devices, "gate": gate(devices, lab),
            "files": files(BOARDS[board_id], release, devices, applied)}


def gate(devices: list[dict], lab: bool) -> dict:
    blockers, waived = [], []
    for d in devices:
        if d["deferred"]:
            waived.append(f"{d['name']}: left out of this release")
        elif d["state"] != "ready":
            blockers.append(f"{d['name']}: {d['action']}")
        elif d["result"] == "fail":
            blockers.append(f"{d['name']}: {d['measured']} {d['metric']} misses target {d['target']}")
        elif d["result"] == "not run":
            blockers.append(f"{d['name']}: test not run")
    if not devices:
        blockers.append("No devices in the probe")
    active = [d for d in devices if not d["deferred"]]
    passed = sum(d["result"] == "pass" for d in active) if lab else 0
    return {"go": not blockers, "blockers": blockers, "waived": waived,
            "covered": sum(d["state"] == "ready" for d in active), "passed": passed, "total": len(active)}


def files(board: dict, release: str, devices: list[dict], applied: set[str]) -> dict[str, str]:
    rel = RELEASES[release]
    out: dict[str, str] = {}
    live = [d for d in devices if not d["deferred"]]
    series = [p for d in live if d["first_state"] == "backport" for p in UPSTREAM[d["module"]]["patches"]]
    if series:
        out["debian/patches/series"] = "".join(
            f"{i:04d}-{slug(p)}.patch\n"
            for i, p in enumerate(series, 1))
    for d in live:
        if d["first_state"] == "package":
            vendor = known_device(d["modalias"])["vendor"]
            name = vendor["module"].replace("_", "-")
            out[f"{name}-dkms/dkms.conf"] = (
                f'PACKAGE_NAME="{name}"\nPACKAGE_VERSION="{vendor["version"]}"\n'
                f'BUILT_MODULE_NAME[0]="{vendor["module"]}"\nDEST_MODULE_LOCATION[0]="/updates/dkms"\nAUTOINSTALL="yes"\n')
            out[f"{name}-dkms/debian/control"] = (
                f"Source: {name}-dkms\nSection: kernel\nPriority: optional\nBuild-Depends: debhelper-compat (= 13), dh-dkms\n\n"
                f"Package: {name}-dkms\nArchitecture: all\nDepends: dkms, ${{misc:Depends}}\n"
                f"Description: {d['name']} kernel module ({vendor['licence']})\n")
    extra = [f"{d['module'].replace('_', '-')}-dkms" for d in live if d["first_state"] == "package"]
    firmware = sorted({blob for d in live if (blob := (known_device(d["modalias"]) or {}).get("firmware"))
                       and blob not in rel["firmware"]})
    out[f"image/{board['image']}.yaml"] = image(board, rel, extra, firmware)
    return out


def slug(subject: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")


def image(board: dict, rel: dict, extra: list[str], firmware: list[str]) -> str:
    seed = {"core": ["ubuntu-core"], "server": ["ubuntu-server", "openssh-server", "libvirt-daemon-system"],
            "desktop": ["ubuntu-desktop"]}[board["image"]]
    lines = [f"series: {rel['series']}", f"architecture: {board['arch']}", f"kernel: \"{rel['kernel']}\"", "packages:"]
    lines += [f"  - {p}" for p in [*seed, "linux-firmware", *extra]]
    if firmware:
        lines.append("firmware-to-add:")
        lines += [f"  - {f}" for f in firmware]
    return "\n".join(lines) + "\n"
