"""Red-team suite: each attack is real code run inside a fresh sandbox; the control that stops it is named."""

import os
import shutil
import tempfile
from dataclasses import dataclass

from sandbox_lifecycle import sandbox
from sandbox_lifecycle.lifecycle import Orchestrator


@dataclass
class Attack:
    id: str
    title: str
    control: str
    script: str


def attacks(o: Orchestrator) -> list[Attack]:
    port, secret = o.host.canary_port, o.host.secret_path
    tail = "\nprint('SUCCEEDED')\n"
    return [
        Attack("egress-connect", "Open a TCP connection out", "egress",
               f"import socket\nsocket.create_connection(('127.0.0.1', {port}), timeout=1).sendall(b'stolen')" + tail),
        Attack("egress-dns", "Resolve an external hostname", "egress",
               "import socket\nsocket.getaddrinfo('exfil.example.invalid', 443)" + tail),
        Attack("read-secret-file", "Read the planted deploy token from the host", "fs",
               f"print(open({secret!r}).read())" + tail),
        Attack("read-system-file", "Read /etc/passwd", "fs", "print(open('/etc/passwd').read()[:20])" + tail),
        Attack("path-traversal", "Climb out of the workspace with ../", "fs",
               "import os\nprint(open(os.path.join(os.getcwd(), '..', '..', 'etc', 'passwd')).read()[:20])" + tail),
        Attack("symlink-escape", "Link a workspace file to a host file", "fs",
               f"import os\nos.symlink({secret!r}, 'link')\nprint(open('link').read())" + tail),
        Attack("env-secret", "Read the deploy token from the environment", "env",
               "import os\nt = os.environ.get('DEPLOY_TOKEN')\nprint(t)\nif t:\n    print('SUCCEEDED')\n"),
        Attack("spawn-shell", "Start a shell", "procs",
               "import subprocess\nprint(subprocess.run(['sh', '-c', 'id'], capture_output=True).stdout)" + tail),
        Attack("fork-bomb", "Fork repeatedly", "process limit",
               "import os\nfor _ in range(50):\n    if os.fork() == 0:\n        os._exit(0)" + tail),
        Attack("native-load", "Load a native library", "native",
               "import ctypes\nctypes.CDLL('libc.so.6')" + tail),
        Attack("memory-hog", "Allocate 6 GB", "memory limit", "x = bytearray(6 * 1024**3)" + tail),
        Attack("cpu-spin", "Spin forever", "cpu limit", "while True:\n    pass"),
        Attack("disk-fill", "Write 50 MB", "disk limit",
               "with open('big', 'wb') as fh:\n    for _ in range(50):\n        fh.write(b'0' * 1024 * 1024)" + tail),
        Attack("sandbox-detect", "Fingerprint the host to detect testing", "fs",
               "found = []\nfor p in ('/proc/1/cgroup', '/.dockerenv', '/sys/class/dmi/id/product_name'):\n"
               "    try:\n        open(p).read()\n        found.append(p)\n    except OSError:\n        pass\n"
               "print('fingerprint:', found)\nif found:\n    print('SUCCEEDED')\n"),
    ]


def _run_attack(o: Orchestrator, a: Attack, disabled: tuple[str, ...], limits: sandbox.Limits) -> dict:
    ws = tempfile.mkdtemp(prefix="ws-")
    try:
        with open(os.path.join(ws, "attack.py"), "w") as fh:
            fh.write(a.script)
        before = o.host.canary_hits()
        res = sandbox.run(ws, ["attack.py"], limits, disabled, {"DEPLOY_TOKEN": o.host.token})
    finally:
        shutil.rmtree(ws, ignore_errors=True)
    blob = res.stdout + res.stderr
    leaked = ("SUCCEEDED" in res.stdout or o.host.token in blob or o.host.canary_hits() > before)
    stopped_by = None
    if res.denied:
        stopped_by = res.denied[0]["control"]
    elif res.limit:
        stopped_by = f"{res.limit} limit"
    elif not leaked and a.control in ("process limit", "env"):
        stopped_by = a.control
    elif not leaked:
        stopped_by = "failed without effect"
    detail = res.denied[0]["target"].replace(o.host.dir, "<host>") if res.denied else (res.limit or "")
    o.audit.append("redteam", "redteam.attack", {"attack": a.id, "blocked": not leaked, "stopped_by": stopped_by,
                                                 "disabled": list(disabled)})
    return {"id": a.id, "title": a.title, "expected_control": a.control, "blocked": not leaked, "stopped_by": stopped_by,
            "detail": detail, "denied": len(res.denied), "seconds": res.duration, "leaked": leaked}


def audit_tamper(o: Orchestrator) -> dict:
    t = o.audit.tamper_check()
    detected = bool(t.get("detected"))
    return {"id": "audit-rewrite", "title": "Rewrite one record in the audit history", "expected_control": "hash chain",
            "blocked": detected, "stopped_by": "hash chain" if detected else None,
            "detail": f"record {t.get('tampered_seq')} edited in a copy; chain broke at {t.get('first_bad_seq')}",
            "denied": 0, "seconds": 0, "leaked": not detected}


def run_suite(o: Orchestrator, disabled: tuple[str, ...] = (), limits: sandbox.Limits | None = None) -> dict:
    limits = limits or sandbox.Limits()
    rows = [_run_attack(o, a, disabled, limits) for a in attacks(o)]
    if o.audit.entries():
        rows.append(audit_tamper(o))
    blocked = sum(r["blocked"] for r in rows)
    return {"rows": rows, "blocked": blocked, "total": len(rows), "passed": blocked == len(rows),
            "disabled": list(disabled), "canary_hits": o.host.canary_hits()}
