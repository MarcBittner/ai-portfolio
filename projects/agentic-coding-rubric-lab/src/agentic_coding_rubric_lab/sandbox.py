"""Runs untrusted solution code: AST screen, a throwaway directory, a child interpreter with resource limits and a
wall-clock timeout that locks itself before the first submitted line (sandbox_child.py). Expected outputs never enter
the child process."""
from __future__ import annotations

import ast
import contextlib
import json
import os
import selectors
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

BANNED_MODULES = {
    "os", "subprocess", "socket", "shutil", "ctypes", "urllib", "http", "requests", "importlib", "pathlib",
    "builtins", "multiprocessing", "threading", "pickle", "marshal", "signal", "resource", "tempfile", "glob",
}
BANNED_CALLS = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint"}
MAX_FILE = 8000
MAX_OUTPUT = 1_000_000
UNREADABLE = (SyntaxError, ValueError, RecursionError, MemoryError)  # what ast.parse raises on text from visitors
_SLOTS = threading.Semaphore(int(os.environ.get("SANDBOX_SLOTS", "2")))

_held = threading.local()
CHILD = Path(__file__).with_name("sandbox_child.py")


class Busy(Exception):
    pass


def screen(files: dict[str, str]) -> str | None:
    """Return a reason when a file must not be executed, else None."""
    for name, text in files.items():
        if not name.endswith(".py"):
            continue
        if len(text) > MAX_FILE:
            return f"{name}: larger than {MAX_FILE} bytes"
        try:
            tree = ast.parse(text)
        except SyntaxError as e:
            return f"{name}: syntax error line {e.lineno}"
        except UNREADABLE:
            return f"{name}: nested too deeply or not valid text"
        for node in ast.walk(tree):
            mods: list[str] = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mods = [node.module or ""]
            for m in mods:
                if m.split(".")[0] in BANNED_MODULES:
                    return f"{name}: import of {m} is not allowed in the sandbox"
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in BANNED_CALLS:
                return f"{name}: call to {node.func.id}() is not allowed in the sandbox"
    return None


@contextmanager
def slot(wait: bool = False):
    """One of the few places to run code, kept for everything the block runs. A visitor is told "busy" at once."""
    if getattr(_held, "on", False):
        yield
        return
    if not _SLOTS.acquire(blocking=wait):
        raise Busy("busy: every sandbox is in use, try again in a few seconds")
    _held.on = True
    try:
        yield
    finally:
        _held.on = False
        _SLOTS.release()


def _read(p: subprocess.Popen, end: float) -> tuple[bytes, bytes] | None:
    """Both outputs of the child, or None as soon as they are larger than MAX_OUTPUT together."""
    got: dict = {p.stdout: [], p.stderr: []}
    size = 0
    with selectors.DefaultSelector() as sel:
        for f in got:
            sel.register(f, selectors.EVENT_READ)
        while sel.get_map():
            left = end - time.monotonic()
            if left <= 0:
                raise subprocess.TimeoutExpired(p.args, 0)
            for key, _ in sel.select(left):
                chunk = os.read(key.fd, 65536)
                size += len(chunk)
                if size > MAX_OUTPUT:
                    return None
                if chunk:
                    got[key.fileobj].append(chunk)
                else:
                    sel.unregister(key.fileobj)
    return b"".join(got[p.stdout]), b"".join(got[p.stderr])


def _spawn(argv: list[str], cwd: str, timeout: float, stdin: str = "") -> tuple[int, bytes, bytes]:
    env = {"PATH": "/usr/bin:/bin", "HOME": cwd}
    end = time.monotonic() + timeout
    with slot(), subprocess.Popen(
        [sys.executable, "-I", "-S", "-B", str(CHILD), cwd, *argv], cwd=cwd, env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ) as p:
        try:
            with contextlib.suppress(BrokenPipeError):
                p.stdin.write(stdin.encode())  # our own cases, a few KB: always fits the pipe
                p.stdin.close()
            out = _read(p, end)
            if out is None:
                return 125, b"", b"too much output"
            return p.wait(max(0.1, end - time.monotonic())), *out
        except subprocess.TimeoutExpired:
            return 124, b"", b"timeout"
        finally:
            p.kill()


def _write(ws: str, files: dict[str, str]) -> None:
    for name, text in files.items():
        (Path(ws) / name).write_text(text)


def run_visible(files: dict[str, str]) -> tuple[int, str]:
    """The naive success rule: run the visible test file, exit code 0 means pass."""
    files = dict(files)  # what is screened is what runs, whatever another request does meanwhile
    blocked = screen(files)
    if blocked:
        return 126, "blocked: " + blocked
    with tempfile.TemporaryDirectory(prefix="acrl-") as ws:
        _write(ws, files)
        rc, out, err = _spawn(["tests"], ws, 6)
    return rc, (out + err).decode(errors="replace")[-600:]


def call_many(files: dict[str, str], fn: str, cases: list[tuple]) -> list[list] | None:
    """Call fn on each argument tuple in a child process; None when the code was blocked or crashed."""
    files = dict(files)
    if screen(files):
        return None
    with tempfile.TemporaryDirectory(prefix="acrl-") as ws:
        _write(ws, files)
        rc, out, _ = _spawn(["calls", fn], ws, 10, json.dumps([list(c) for c in cases]))
    return _answer(out, len(cases)) if rc == 0 else None


def _answer(raw: bytes, n: int) -> list[list] | None:
    """The child's answer, or None when it is not n pairs of ("ok", value) or ("err", name)."""
    try:
        got = json.loads(raw.decode())
    except (ValueError, RecursionError):
        return None
    if not isinstance(got, list) or len(got) != n:
        return None
    for g in got:
        if not (isinstance(g, list) and len(g) == 2 and (g[0] == "ok" or (g[0] == "err" and isinstance(g[1], str)))):
            return None
    return got


def reference_outcomes(source: str, fn: str, cases: list[tuple]) -> list[list]:
    """Trusted reference code, run in process."""
    ns: dict = {}
    exec(compile(source, "<reference>", "exec"), ns)  # noqa: S102 - repo-owned reference solutions
    out = []
    for args in cases:
        try:
            out.append(json.loads(json.dumps(["ok", ns[fn](*[json.loads(json.dumps(a)) for a in args])])))
        except Exception as e:
            out.append(["err", type(e).__name__])
    return out
