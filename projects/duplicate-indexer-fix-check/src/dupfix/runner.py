"""Run the playbook with real ansible-core, connection local, one server folder as one host."""

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
ANSIBLE = PROJECT / "ansible"


def inventory(root, servers):
    hosts = {name: {"server_dir": str(Path(root) / name)} for name in servers}
    path = Path(root) / "inventory.yaml"
    path.write_text(json.dumps({"all": {"hosts": hosts, "vars": {
        "ansible_connection": "local", "ansible_python_interpreter": sys.executable}}}))
    return path


def environment(root, events, break_after=None):
    home = Path(root) / "ansible-home"
    env = dict(
        os.environ,
        ANSIBLE_HOME=str(home),
        ANSIBLE_LOCAL_TEMP=str(home / "tmp"),
        ANSIBLE_REMOTE_TEMP=str(home / "remote"),
        ANSIBLE_LIBRARY=str(ANSIBLE / "library"),
        ANSIBLE_FILTER_PLUGINS=str(ANSIBLE / "filter_plugins"),
        ANSIBLE_CALLBACK_PLUGINS=str(ANSIBLE / "callback_plugins"),
        ANSIBLE_CALLBACKS_ENABLED="progress",
        ANSIBLE_PIPELINING="True",
        ANSIBLE_FORKS="2",
        ANSIBLE_NOCOLOR="1",
        ANSIBLE_DEPRECATION_WARNINGS="False",
        ANSIBLE_NOCOWS="1",
        PYTHONWARNINGS="ignore",
        PYTHONPATH=os.pathsep.join([str(PROJECT / "src"), os.environ.get("PYTHONPATH", "")]),
        LC_ALL="C.UTF-8",
        DUPFIX_EVENTS=str(events),
    )
    if break_after:
        env["DUPFIX_BREAK_AFTER"] = break_after
    return env


def read_events(path):
    try:
        lines = Path(path).read_text().splitlines(keepends=True)
    except FileNotFoundError:
        return []
    return [json.loads(line) for line in lines if line.endswith("\n")]


def play(root, servers, rule, check=False, break_after=None, on_events=None):
    """Run fix.yml on `servers` in this order. Returns events, output, exit code and seconds."""
    events = Path(root) / "events.jsonl"
    events.unlink(missing_ok=True)
    binary = shutil.which("ansible-playbook") or str(Path(sys.executable).with_name("ansible-playbook"))
    command = [binary, "-i", str(inventory(root, servers)), str(ANSIBLE / "fix.yml"), "-e", f"rule={rule}"]
    if check:
        command.append("--check")
    began = time.monotonic()
    log = Path(root) / "ansible.log"
    with open(log, "w") as out:
        process = subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT, start_new_session=True,
                                   env=environment(root, events, break_after), cwd=root)
        try:
            while process.poll() is None:
                if time.monotonic() - began > 120:
                    os.killpg(process.pid, signal.SIGKILL)
                if on_events:
                    on_events(read_events(events))
                time.sleep(0.2)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
    return {"events": read_events(events), "output": log.read_text().replace(str(root), "/servers").replace(str(ANSIBLE), "ansible"), "code": process.returncode,
            "seconds": round(time.monotonic() - began, 1), "command": " ".join(
                ["ansible-playbook", "-i", "inventory.yaml", "ansible/fix.yml", "-e", f"rule={rule}"]
                + (["--check"] if check else []))}
