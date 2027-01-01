"""What is really there on one server folder: its programs, data, memory and disk.

The Ansible modules and the web page both read through this file.
"""

import json
import os
import signal
import socket
import subprocess
import time
from pathlib import Path

import yaml

LOW = 0.15  # a server is short of memory or disk below this share


def run_files(server):
    return sorted(Path(server, "run").glob("*.json"))


def alive(pid, server):
    """True while this pid is a running program of this server (not a reused pid, not a zombie)."""
    try:
        command = Path(f"/proc/{pid}/cmdline").read_bytes()
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except (FileNotFoundError, ProcessLookupError):
        return False
    return state != "Z" and os.fsencode(str(Path(server) / "run") + os.sep) in command


def resident_kb(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    return 0


def started_at(pid):
    ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    return ticks / os.sysconf("SC_CLK_TCK")


def uptime():
    return float(Path("/proc/uptime").read_text().split()[0])


def ask(port, message, timeout=1.0):
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as connection:
        connection.sendall(message.encode())
        parts = []
        while part := connection.recv(4096):
            parts.append(part)
    return b"".join(parts).decode()


def programs(server):
    found = []
    for path in run_files(server):
        try:
            info = json.loads(path.read_text())
            if not alive(info["pid"], server):
                continue
            status = json.loads(ask(info["port"], "status"))
            info.update(
                rss_kb=resident_kb(info["pid"]),
                started=started_at(info["pid"]),
                age_s=round(uptime() - started_at(info["pid"])),
                asked_lately=status["asked_lately"],
                network=status["network"],
            )
        except (OSError, ValueError, KeyError, IndexError):
            continue  # it ended while we were reading it
        found.append(info)
    return sorted(found, key=lambda p: p["started"])


def du_kb(path):
    out = subprocess.run(["du", "-sk", str(path)], capture_output=True, text=True, check=False).stdout
    return int(out.split()[0]) if out else 0


def limits(server):
    return json.loads(Path(server, "server.json").read_text())


def memory(server, running):
    """Total, system and cache are set for each server; what the programs hold is measured."""
    size = limits(server)
    held = sum(p["rss_kb"] for p in running) / 1024
    free = max(size["total_mb"] - size["system_mb"] - size["cache_mb"] - held, 0.5)
    available = free + size["cache_back_mb"]
    return {
        "total": size["total_mb"],
        "used": round(size["total_mb"] - free - size["cache_mb"], 1),
        "free": round(free, 1),
        "cache": size["cache_mb"],
        "available": round(available, 1),
        "low": available < LOW * size["total_mb"],
    }


def disk(server):
    size = limits(server)["disk_mb"]
    used = du_kb(server) / 1024
    free = max(size - used, 0)
    return {"size": size, "used": round(used, 1), "free": round(free, 1), "low": free < LOW * size}


def block_numbers(data):
    """{block number: hash} of one data folder. A half-written line counts for nothing."""
    found = {}
    try:
        with open(Path(data, "blocks.jsonl")) as lines:
            for line in lines:
                try:
                    row = json.loads(line)
                    found[row["block"]] = row["hash"]
                except (ValueError, KeyError):
                    continue
    except FileNotFoundError:
        pass
    return found


def missing_records(kept_data, other_data):
    kept = block_numbers(kept_data)
    return sorted(block for block, digest in block_numbers(other_data).items() if kept.get(block) != digest)


def data_folders(server):
    found = []
    for path in sorted(Path(server, "volumes").glob("*_data")):
        try:
            network = Path(path, "network").read_text()
        except FileNotFoundError:
            network = None
        found.append({"project": path.name.removesuffix("_data"), "path": str(path), "network": network})
    return found


def normalize(folder_name):
    """Compose keeps lower-case letters, digits, dashes and underscores, and starts on a letter or digit."""
    kept = "".join(c for c in folder_name.lower() if c.isascii() and (c.isalnum() or c in "-_"))
    return kept.lstrip("-_")


def compose_folders(server):
    found = []
    for path in sorted(Path(server).glob("*/compose.yaml")):
        document = yaml.safe_load(path.read_text())
        found.append({
            "folder": path.parent.name,
            "file": str(path),
            "name_line": document.get("name"),
            "project": document.get("name") or normalize(path.parent.name),
        })
    return found


def facts(server):
    running = programs(server)
    return {
        "server": Path(server).name,
        "server_dir": str(server),
        "copies": running,
        "data": data_folders(server),
        "folders": compose_folders(server),
        "memory": memory(server, running),
        "disk": disk(server),
    }


def stop(server, project, service, wait=5.0):
    """End the program of one project. Returns False when it was not running."""
    path = Path(server, "run", f"{project}.{service}.json")
    try:
        pid = json.loads(path.read_text())["pid"]
    except (FileNotFoundError, ValueError, KeyError):
        return False
    if not alive(pid, server):
        path.unlink(missing_ok=True)
        return False
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + wait
    while alive(pid, server):
        if time.monotonic() > deadline:
            os.kill(pid, signal.SIGKILL)
        time.sleep(0.02)
    path.unlink(missing_ok=True)
    return True
