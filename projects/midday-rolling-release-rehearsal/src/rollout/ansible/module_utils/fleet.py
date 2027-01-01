"""Start and stop one server process. Used by the Ansible module and by the lab."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

SERVER = "server_process.py"


def pid_of(root):
    try:
        return int(Path(root, "server.pid").read_text())
    except (OSError, ValueError):
        return None


def alive(pid):
    if not pid:
        return False
    try:
        # A killed server stays listed as a zombie until its parent collects it.
        return Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1][0] != "Z"
    except OSError:
        return False


def running_release(root):
    """The release the live process was started with, or None."""
    if not alive(pid_of(root)):
        return None
    try:
        return Path(root, "running.json").read_text()
    except OSError:
        return None


def start(root, port, name, script):
    release = Path(root, "release.json").read_text()
    with open(Path(root, "server.log"), "ab") as log:
        proc = subprocess.Popen(
            [sys.executable, "-I", "-S", str(script), str(root), str(port), name],
            stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
        )
    Path(root, "server.pid").write_text(str(proc.pid))
    Path(root, "running.json").write_text(release)
    return proc


def stop(root, timeout=3.0):
    pid = pid_of(root)
    if not alive(pid):
        return False
    os.kill(pid, signal.SIGTERM)
    end = time.monotonic() + timeout
    while alive(pid):
        if time.monotonic() > end:
            os.kill(pid, signal.SIGKILL)
            break
        time.sleep(0.02)
    return True
