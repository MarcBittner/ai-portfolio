"""The Quadlet service file, Podman's own reading of it, and the Ansible playbook that installs it."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from .form import Request
from .rules import volume

OUTPUT_MOST = 8000


def container_file(req: Request) -> str:
    """Only for a request that passed every rule."""
    lines = [
        "# Written by the run permit check from a passed request.",
        "[Unit]", f"Description={req.name}", "",
        "[Container]", f"Image={req.image}", f"ContainerName={req.name}", f"User={req.user}",
        "ReadOnly=true", "ReadOnlyTmpfs=false", "NoNewPrivileges=true", "DropCapability=all",
        f"PidsLimit={req.processes}",
        # Quadlet 5.4 has no Memory= key, so the limit is handed to podman run.
        f"PodmanArgs=--memory={req.memory}",
        *[f"PublishPort={h}:{c}" for h, c in req.ports],
        *([f"Environment={req.log_setting}={req.log_file}"] if req.log_setting and req.log_file else []),
        *[volume(req.name, f) for f in req.folders],
        *[f"Secret={p.secret},type=env,target={p.name}" for p in req.passwords],
        "", "[Service]", "Restart=always", "",
        "[Install]", "WantedBy=default.target", "",
    ]
    return "\n".join(lines)


def quadlet_path() -> str | None:
    for path in (os.environ.get("QUADLET_BIN"), "/usr/libexec/podman/quadlet", "/usr/lib/podman/quadlet"):
        if path and os.access(path, os.X_OK):
            return path
    return shutil.which("quadlet")


def generate(name: str, text: str) -> tuple[str | None, str | None]:
    """Let Podman's generator read the file. It starts no container. Returns (unit, None) or (None, error)."""
    program = quadlet_path()
    if not program:
        return None, "Podman's generator is not installed here, so no file can be passed."
    with tempfile.TemporaryDirectory() as made:
        folder = os.path.realpath(made)  # the generator prints resolved paths
        Path(folder, f"{name}.container").write_text(text)
        try:
            done = subprocess.run([program, "-dryrun", "-user"], env={"QUADLET_UNIT_DIRS": folder},
                                  capture_output=True, text=True, timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None, "Podman's generator did not answer."
        errors = done.stderr.replace(folder + "/", "")
    unit = done.stdout.partition(f"---{name}.service---\n")[2]
    if done.returncode != 0 or not unit:
        said = [line.split(": ", 1)[-1] for line in errors.splitlines() if "Loading source" not in line]
        return None, "\n".join(said)[:OUTPUT_MOST] or "Podman's generator wrote no unit."
    return unit.strip()[:OUTPUT_MOST].replace(folder, f"/home/svc-{name}/.config/containers/systemd"), None


class _Dumper(yaml.SafeDumper):
    pass


def _text(dumper: yaml.SafeDumper, value: str):
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|" if "\n" in value else None)


_Dumper.add_representer(str, _text)


def playbook(req: Request) -> str:
    """A rootless service of its own account, installed with modules that ship with Ansible."""
    account = f"svc-{req.name}"
    home = f"/home/{account}"
    as_account = {"become_user": account}
    tasks = [
        {"name": "Account for the service", "ansible.builtin.user": {"name": account, "home": home},
         "register": "account"},
        {"name": "Let it run without anyone logged in",
         "ansible.builtin.command": {"cmd": f"loginctl enable-linger {account}",
                                     "creates": f"/var/lib/systemd/linger/{account}"}},
    ]
    folders = [f"{home}/{volume(req.name, f).split(':')[0].removeprefix('Volume=%h/')}"
               for f in req.folders if f != "/tmp"]
    tasks.append({"name": "Folders for the service", **as_account,
                  "ansible.builtin.file": {"path": "{{ item }}", "state": "directory", "mode": "0750"},
                  "loop": [f"{home}/.config/containers/systemd", *folders]})
    for p in req.passwords:
        tasks.append({"name": f"The secret {p.secret} must already exist", **as_account,
                      "ansible.builtin.command": f"podman secret exists {p.secret}", "changed_when": False})
    tasks += [
        {"name": "Put the service file on the server", **as_account,
         "ansible.builtin.copy": {"dest": f"{home}/.config/containers/systemd/{req.name}.container",
                                  "mode": "0640", "content": container_file(req)}},
        {"name": "Let systemd read it and start the service", **as_account,
         "ansible.builtin.systemd_service": {"name": f"{req.name}.service", "scope": "user",
                                             "daemon_reload": True, "state": "restarted"},
         "environment": {"XDG_RUNTIME_DIR": "/run/user/{{ account.uid }}"}},
    ]
    play = [{"name": f"Install {req.name}", "hosts": "container_hosts", "become": True, "tasks": tasks}]
    return yaml.dump(play, Dumper=_Dumper, sort_keys=False, width=1000)
