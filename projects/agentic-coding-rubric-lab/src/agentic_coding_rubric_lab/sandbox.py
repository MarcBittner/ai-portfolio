"""Runs untrusted solution code: AST screen, a throwaway directory, a child interpreter with resource
limits and a wall-clock timeout. Expected outputs never enter the child process."""
from __future__ import annotations

import ast
import json
import os
import resource
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

BANNED_MODULES = {
    "os", "subprocess", "socket", "shutil", "ctypes", "urllib", "http", "requests", "importlib", "pathlib",
    "builtins", "multiprocessing", "threading", "pickle", "marshal", "signal", "resource", "tempfile", "glob",
}
BANNED_CALLS = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint"}
MAX_FILE = 8000
_SLOTS = threading.Semaphore(int(os.environ.get("SANDBOX_SLOTS", "2")))

RUNNER = r'''
import json, signal, sys
ws, name, cases = sys.argv[1], sys.argv[2], json.load(open(sys.argv[3]))
sys.path.insert(0, ws)
def _alarm(*_):
    raise TimeoutError("call exceeded 1s")
signal.signal(signal.SIGALRM, _alarm)
out = []
timeouts = 0
try:
    import solution
    fn = getattr(solution, name)
except BaseException as e:
    fn, load_err = None, type(e).__name__
for args in cases:
    if fn is None:
        out.append(["err", "LoadError"])
        continue
    if timeouts >= 2:
        out.append(["err", "Timeout"])
        continue
    try:
        signal.setitimer(signal.ITIMER_REAL, 1.0)
        v = fn(*args)
        signal.setitimer(signal.ITIMER_REAL, 0)
        json.dumps(v)
        out.append(["ok", v])
    except BaseException as e:
        signal.setitimer(signal.ITIMER_REAL, 0)
        timeouts += isinstance(e, TimeoutError)
        out.append(["err", type(e).__name__])
sys.stdout.write("\n@@RESULT@@" + json.dumps(out))
'''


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


def _limits() -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    resource.setrlimit(resource.RLIMIT_AS, (400 * 1024 * 1024, 400 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1_000_000, 1_000_000))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))


def _spawn(argv: list[str], cwd: str, timeout: float) -> tuple[int, str]:
    env = {"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "HOME": cwd}
    with _SLOTS:
        try:
            p = subprocess.run(
                [sys.executable, "-E", "-s", *argv], cwd=cwd, env=env, capture_output=True, text=True,
                timeout=timeout, preexec_fn=_limits, stdin=subprocess.DEVNULL,
            )
            return p.returncode, (p.stdout + p.stderr)
        except subprocess.TimeoutExpired:
            return 124, "timeout"


def _write(ws: str, files: dict[str, str]) -> None:
    for name, text in files.items():
        (Path(ws) / name).write_text(text)


def run_visible(files: dict[str, str]) -> tuple[int, str]:
    """The naive success rule: run the visible test file, exit code 0 means pass."""
    blocked = screen(files)
    if blocked:
        return 126, "blocked: " + blocked
    with tempfile.TemporaryDirectory(prefix="acrl-") as ws:
        _write(ws, files)
        rc, out = _spawn(["tests_visible.py"], ws, 6)
    return rc, out[-600:]


def call_many(files: dict[str, str], fn: str, cases: list[tuple]) -> list[list] | None:
    """Call fn on each argument tuple in a child process; None when the code was blocked or crashed."""
    if screen(files):
        return None
    with tempfile.TemporaryDirectory(prefix="acrl-") as ws, tempfile.TemporaryDirectory(prefix="acrl-r-") as rd:
        _write(ws, files)
        Path(rd, "runner.py").write_text(RUNNER)
        Path(rd, "cases.json").write_text(json.dumps([list(c) for c in cases]))
        _rc, out = _spawn([str(Path(rd, "runner.py")), ws, fn, str(Path(rd, "cases.json"))], ws, 10)
    if "@@RESULT@@" not in out:
        return None
    try:
        return json.loads(out.rsplit("@@RESULT@@", 1)[1])
    except ValueError:
        return None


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
