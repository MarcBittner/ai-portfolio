"""One cleaning run: a list of steps, executed one at a time and saved after each."""

import shutil
import subprocess
from pathlib import Path

from wipecheck import disks, fault


def new(folder: Path, server: str, read_back: bool, replaced: bool) -> dict:
    disks.make(folder, server, replaced)
    numbers = range(1, len(disks.SERVERS[server]["disks"]) + 1)
    steps = [{"kind": "look", "title": "Look for old data on every disk"}]
    steps += [{"kind": "wipe", "disk": n, "title": f"Write over all of disk {n}"} for n in numbers]
    if read_back:
        steps += [{"kind": "read", "disk": n, "title": f"Read back disk {n}, every block"} for n in numbers]
    steps += [{"kind": "hardware", "title": "Check the disks against the server's record"}]
    for step in steps:
        step |= {"status": "waiting", "result": ""}
    return {
        "server": server, "read_back": read_back, "replaced": replaced, "steps": steps,
        "done": False, "verdict": None, "left_behind": None,
    }


def advance(run: dict, folder: Path) -> None:
    step = next(s for s in run["steps"] if s["status"] == "waiting")
    ok, result, disk = ACTIONS[step["kind"]](run, folder, step.get("disk"))
    step |= {"status": "done" if ok else "failed", "result": result}
    if not ok:
        for other in run["steps"]:
            if other["status"] == "waiting":
                other["status"] = "not run"
        finish(run, folder, {"ready": False, "disk": disk, "reason": result})
    elif all(s["status"] == "done" for s in run["steps"]):
        how = "read back empty" if run["read_back"] else "was written over; nothing was read back"
        finish(run, folder, {"ready": True, "disk": None, "reason": f"Every disk {how}. The hardware matches."})


def finish(run: dict, folder: Path, verdict: dict) -> None:
    """Adds what the next customer could still read, whatever the run concluded."""
    left = {"disk": None, "blocks": 0, "lines": 0, "samples": []}
    for item in disks.record(run["server"], run["replaced"]):
        used, lines = disks.scan(disks.image(folder, item["disk"]))
        if used:
            left = {"disk": item["disk"], "blocks": len(used), "lines": len(lines), "samples": lines[::37][:4]}
    run |= {"done": True, "verdict": verdict, "left_behind": left}


def look(run, folder, _disk):
    found = []
    for item in disks.record(run["server"], run["replaced"]):
        _, lines = disks.scan(disks.image(folder, item["disk"]))
        found.append(f"Disk {item['disk']}: {len(lines):,} lines")
    return True, "The last customer's data is readable. " + ", ".join(found) + ".", None


def wipe(run, folder, disk):
    path = disks.image(folder, disk)
    server = disks.SERVERS[run["server"]]
    worn = disks.WORN_BLOCKS if disk == server["worn"] and not run["replaced"] else []
    done = subprocess.run(
        [shutil.which("shred") or "shred", "-n", "1", "-z", "-x", str(path)],
        env=fault.env_for(path, worn), capture_output=True, text=True, timeout=30, check=False,
    )
    if done.returncode:
        return False, f"shred could not write over disk {disk} (exit code {done.returncode}).", disk
    return True, "shred wrote random bytes, then zeros, and reported success (exit code 0).", None


def read(run, folder, disk):
    used, lines = disks.scan(disks.image(folder, disk))
    if used:
        reason = (
            f"Disk {disk}: {len(used)} of {disks.BLOCKS} blocks still hold old data ({len(lines):,} lines), "
            f"the first is block {used[0]}. The disk said it was written over, and it was not."
        )
        return False, reason, disk
    return True, f"All {disks.BLOCKS} blocks are empty.", None


def hardware(run, folder, _disk):
    record = disks.record(run["server"], run["replaced"])
    present = len(list(folder.glob("disk*.img")))
    if present != len(record):
        return False, f"The record lists {len(record)} disks, {present} were found.", None
    for item in record:
        number = item["disk"]
        found = disks.label(folder, number).read_text().strip()
        size = disks.image(folder, number).stat().st_size
        if found != item["serial"]:
            return False, f"Disk {number} has serial {found}, the record says {item['serial']}.", number
        if size != item["bytes"]:
            return False, f"Disk {number} holds {size:,} bytes, the record says {item['bytes']:,}.", number
    return True, f"{present} disks found, with the serial numbers and sizes on record.", None


ACTIONS = {"look": look, "wipe": wipe, "read": read, "hardware": hardware}
