"""The start script. Docker does not run here, so this follows Compose's naming rule itself.

The project name is the top-level `name:` of the file, otherwise the name of the folder that holds it.
Each project gets its own data folder (`<project>_data`), and `up` leaves a running project alone.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import yaml

from . import host

PROGRAM = str(Path(__file__).with_name("indexer.py"))


def spawn_detached(command):
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, start_new_session=True)


def up(server, folder, beat=None, spawn=spawn_detached):
    """Start what `folder/compose.yaml` lists. Returns the project name and the services it started."""
    server, folder = Path(server), Path(folder)
    document = yaml.safe_load((folder / "compose.yaml").read_text())
    project = document.get("name") or host.normalize(folder.name)
    running = {(p["project"], p["service"]) for p in host.programs(server)}
    started = []
    (server / "run").mkdir(exist_ok=True)
    for service, spec in document["services"].items():
        if (project, service) in running:
            continue
        settings = spec.get("environment", {})
        run_file = server / "run" / f"{project}.{service}.json"
        command = [sys.executable, "-I", "-S", PROGRAM, "--run-file", str(run_file), "--project", project,
                   "--service", service, "--hold-mb", str(settings["HOLD_MB"]),
                   "--network", str(settings.get("NETWORK", "none"))]
        if "volumes" in spec:
            command += ["--data", str(server / "volumes" / f"{project}_data"),
                        "--start-block", str(settings["START_BLOCK"]), "--head", str(settings["HEAD_BLOCK"])]
        if beat:
            command += ["--beat", str(beat)]
        run_file.unlink(missing_ok=True)
        process = spawn(command)
        deadline = time.monotonic() + 20
        while not run_file.exists():
            if process.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError(f"{service} of project {project} did not start on {server.name}")
            time.sleep(0.01)
        started.append(service)
        os.utime(run_file)
    return project, started
