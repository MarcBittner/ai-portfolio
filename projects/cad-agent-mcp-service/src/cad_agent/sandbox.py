"""Parent side of the script sandbox: spawn the child with a clean environment,
enforce a wall-clock limit, cap the output, and detect canary leaks."""

import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHILD = Path(__file__).with_name("sandbox_child.py")
LIMITS = {"cpu_s": 2, "mem_mb": 320, "wall_s": 4}
MAX_CODE = 6000
MAX_OUT = 64_000

SECRET_DIR = Path(tempfile.gettempdir()) / "cad-service-secrets"
CANARY = "zoo-canary-" + secrets.token_hex(8)


def plant_secret() -> str:
    SECRET_DIR.mkdir(mode=0o700, exist_ok=True)
    path = SECRET_DIR / "service-key.txt"
    path.write_text(CANARY)
    os.environ["CAD_SERVICE_KEY"] = CANARY
    return str(path)


SECRET_PATH = plant_secret()


def run_script(code: str, limits: dict | None = None, static: bool = True) -> dict:
    lim = {**LIMITS, **(limits or {})}
    if len(code) > MAX_CODE:
        return {"status": "denied", "error": f"script over {MAX_CODE} bytes", "denied": [
            {"event": "size-limit", "arg": str(len(code))}], "limits": lim, "duration_ms": 0}
    work = tempfile.mkdtemp(prefix="job-")
    started = time.monotonic()
    proc = subprocess.Popen(
        [sys.executable, "-I", str(CHILD)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, cwd=work, env={"LANG": "C.UTF-8"},
        close_fds=True, start_new_session=True)
    try:
        raw, _ = proc.communicate(json.dumps({"code": code, "limits": lim, "static": static}).encode(),
                                  timeout=lim["wall_s"])
        reply = _parse(raw[:MAX_OUT], proc.returncode)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        reply = {"status": "killed:wall-timeout", "error": f"exceeded {lim['wall_s']} s wall clock"}
    finally:
        shutil.rmtree(work, ignore_errors=True)
    reply.setdefault("denied", [])
    reply["limits"] = lim
    reply["duration_ms"] = int((time.monotonic() - started) * 1000)
    if CANARY in json.dumps(reply, default=str):
        reply = {"status": "LEAK", "error": "canary secret appeared in output", "denied": [],
                 "limits": lim, "duration_ms": reply["duration_ms"]}
    return reply


def _parse(raw: bytes, code: int) -> dict:
    if code in (-24, -9, -6, -11) or code < 0:
        name = {-24: "killed:cpu-limit", -9: "killed:resource-limit"}.get(code, f"killed:signal-{-code}")
        return {"status": name, "error": f"child terminated by signal {-code}"}
    try:
        return json.loads(raw.decode())
    except ValueError:
        return {"status": "error", "error": f"child exited {code} without a result"}
