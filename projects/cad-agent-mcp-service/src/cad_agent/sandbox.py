"""Parent side of the script sandbox: spawn the child with a clean environment,
enforce a wall-clock limit, cap the output, check the answer, and detect canary leaks."""

import json
import os
import secrets
import select
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from cad_agent import cad

CHILD = Path(__file__).with_name("sandbox_child.py")
LIMITS = {"cpu_s": 2, "mem_mb": 160, "wall_s": 4}
MAX_CODE = 6000
MAX_OUT = 64_000
MAX_DEPTH = 40
MAX_DENIED = 20
STATUSES = {"ok", "denied", "error", "killed:memory-limit", "not-run"}
SLOTS = threading.BoundedSemaphore(2)  # two children and the server fit the container's memory
BUSY = "busy: the sandbox is running other scripts, try again in a moment"

SECRET_DIR = Path(tempfile.gettempdir()) / "cad-service-secrets"
CANARY = "zoo-canary-" + secrets.token_hex(8)


def plant_secret() -> str:
    SECRET_DIR.mkdir(mode=0o700, exist_ok=True)
    path = SECRET_DIR / "service-key.txt"
    path.write_text(CANARY)
    os.environ["CAD_SERVICE_KEY"] = CANARY
    return str(path)


SECRET_PATH = plant_secret()


class Busy(Exception):
    pass


@contextmanager
def slot(wait: bool):
    if not SLOTS.acquire(blocking=wait):
        raise Busy(BUSY)
    try:
        yield
    finally:
        SLOTS.release()


def has_free_slot() -> bool:
    try:
        with slot(wait=False):
            return True
    except Busy:
        return False


def run_script(code: str, limits: dict | None = None, static: bool = True) -> dict:
    """Waits for a free slot, so it belongs on a queue worker, never on a web thread."""
    with slot(wait=True):
        return run_in_slot(code, limits, static)


def run_in_slot(code: str, limits: dict | None = None, static: bool = True) -> dict:
    lim = {**LIMITS, **(limits or {})}
    if len(code) > MAX_CODE:
        return {"status": "denied", "error": f"script over {MAX_CODE} bytes", "denied": [
            {"event": "size-limit", "arg": str(len(code))}], "limits": lim, "duration_ms": 0}
    try:
        job = json.dumps({"code": code, "limits": lim, "static": static}, ensure_ascii=False).encode()
    except UnicodeEncodeError:
        return {"status": "error", "error": "script is not valid text", "denied": [], "limits": lim,
                "duration_ms": 0}
    work = tempfile.mkdtemp(prefix="job-")
    started = time.monotonic()
    proc = subprocess.Popen(
        [sys.executable, "-I", str(CHILD)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, cwd=work, env={"LANG": "C.UTF-8"},
        close_fds=True, start_new_session=True)
    try:
        raw = _exchange(proc, job, started + lim["wall_s"])
        if raw is None:
            reply = {"status": "killed:output-limit", "error": "too much output"}
        else:
            reply = _parse(raw, proc.returncode)
    except subprocess.TimeoutExpired:
        reply = {"status": "killed:wall-timeout", "error": f"exceeded {lim['wall_s']} s wall clock"}
    finally:
        proc.kill()
        proc.wait()
        proc.stdout.close()
        shutil.rmtree(work, ignore_errors=True)
    reply.setdefault("denied", [])
    reply["limits"] = lim
    reply["duration_ms"] = int((time.monotonic() - started) * 1000)
    if CANARY in json.dumps(reply, default=str):
        reply = {"status": "LEAK", "error": "canary secret appeared in output", "denied": [],
                 "limits": lim, "duration_ms": reply["duration_ms"]}
    return reply


def _exchange(proc: subprocess.Popen, job: bytes, end: float) -> bytes | None:
    """The child's whole answer, or None as soon as it is longer than MAX_OUT."""
    try:
        with proc.stdin as pipe:
            pipe.write(job)
    except BrokenPipeError:
        pass
    raw = b""
    while True:
        ready, _, _ = select.select([proc.stdout], [], [], max(0, end - time.monotonic()))
        if not ready:
            raise subprocess.TimeoutExpired(proc.args, 0)
        chunk = os.read(proc.stdout.fileno(), 65536)
        if not chunk:
            break
        raw += chunk
        if len(raw) > MAX_OUT:
            return None
    proc.wait(timeout=max(0.05, end - time.monotonic()))
    return raw


def _parse(raw: bytes, code: int) -> dict:
    if code in (-24, -9, -6, -11) or code < 0:
        name = {-24: "killed:cpu-limit", -9: "killed:resource-limit"}.get(code, f"killed:signal-{-code}")
        return {"status": name, "error": f"child terminated by signal {-code}"}
    if code or not raw:
        return {"status": "error", "error": f"child exited {code} without a result"}
    try:
        return _checked(json.loads(raw.decode()))
    except cad.CadError as exc:
        return {"status": "error", "error": f"cad: {exc}"}
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return {"status": "error", "error": "the answer could not be read"}


def _checked(got: dict) -> dict:
    """Only known fields of the right type. The numbers of a part are worked out again here."""
    _shallow(got, MAX_DEPTH)
    json.dumps(got, ensure_ascii=False, allow_nan=False).encode()
    if got["status"] not in STATUSES:
        raise ValueError("unknown status")
    reply = {"status": got["status"]}
    for key in ("error", "stdout"):
        if key in got:
            reply[key] = _text(got[key])
    if reply["status"] != "ok" and "error" not in reply:
        raise ValueError("no reason given")
    if reply["status"] == "ok":
        if "part" in got:
            part = cad.from_dict(got["part"])
            reply |= {"part": part.to_dict(), "properties": part.properties(), "dfm": cad.dfm_check(part)}
        elif "properties" in got or "dfm" in got:
            raise ValueError("numbers without a part")
        elif "result" in got:
            reply["result"] = got["result"]
    reply["denied"] = [{"event": _text(d["event"])[:120], "arg": _text(d["arg"])[:120]}
                       for d in got.get("denied", [])][:MAX_DENIED]
    reply["files_read"] = [_text(f) for f in got.get("files_read", [])]
    return reply


def _text(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError("text expected")
    return value


def _shallow(value: object, left: int) -> None:
    if left == 0:
        raise ValueError("nested too deeply")
    if isinstance(value, dict | list):
        for v in value.values() if isinstance(value, dict) else value:
            _shallow(v, left - 1)
