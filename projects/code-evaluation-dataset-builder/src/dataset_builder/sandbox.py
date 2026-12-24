"""Runs untrusted Python in a child interpreter: isolated mode, empty env, rlimits, kernel lock, wall timeout.

The child is not trusted: its output is capped while it is read and its answer is checked before anyone uses it.
"""

import json
import os
import selectors
import subprocess
import sys
import time
from pathlib import Path

from dataset_builder.screen import ALLOWED_IMPORTS

RUNNER = Path(__file__).with_name("_runner.py")
WALL_SECONDS = 8.0
MAX_OUTPUT = 1_000_000
MAX_DEPTH = 200
CASE_KEYS = {"ok", "error", "got", "expected", "ms"}


class _Stopped(Exception):
    pass


def _exchange(proc: subprocess.Popen, data: bytes, wall: float) -> tuple[bytes, bytes]:
    """Sends the request and reads both outputs: at most MAX_OUTPUT bytes together, at most ``wall`` seconds."""
    end = time.monotonic() + wall
    chunks: dict = {proc.stdout: [], proc.stderr: []}
    size = 0
    with selectors.DefaultSelector() as sel:
        os.set_blocking(proc.stdin.fileno(), False)
        sel.register(proc.stdin, selectors.EVENT_WRITE)
        for stream in chunks:
            sel.register(stream, selectors.EVENT_READ)
        while sel.get_map():
            left = end - time.monotonic()
            if left <= 0:
                raise TimeoutError
            for key, _ in sel.select(left):
                stream = key.fileobj
                if stream is proc.stdin:
                    try:
                        data = data[os.write(stream.fileno(), data[:65536]):]
                    except BrokenPipeError:
                        data = b""
                    if not data:
                        sel.unregister(stream)
                        stream.close()
                    continue
                chunk = os.read(stream.fileno(), 65536)
                size += len(chunk)
                if size > MAX_OUTPUT:
                    raise _Stopped("too much output, stopped after 1 MB")
                if chunk:
                    chunks[stream].append(chunk)
                else:
                    sel.unregister(stream)
    try:
        proc.wait(max(0.1, end - time.monotonic()))
    except subprocess.TimeoutExpired:
        raise TimeoutError from None
    return b"".join(chunks[proc.stdout]), b"".join(chunks[proc.stderr])


def _too_deep(value) -> bool:
    level = [value]
    for _ in range(MAX_DEPTH):
        level = [x for v in level if isinstance(v, list | dict) for x in (v.values() if isinstance(v, dict) else v)]
        if not level:
            return False
    return True


def _is_case(rec) -> bool:
    return (
        isinstance(rec, dict) and set(rec) == CASE_KEYS and isinstance(rec["ok"], bool)
        and (rec["error"] is None or isinstance(rec["error"], str))
        and type(rec["ms"]) in (int, float) and 0 <= rec["ms"] <= WALL_SECONDS * 1000
        and not (rec["ok"] and (rec["error"] is not None or rec["got"] != rec["expected"]))
    )


def _answer(raw: bytes, n_cases: int) -> dict | None:
    """The child's answer, or None when it does not have the agreed shape."""
    try:
        data = json.loads(raw.decode())
        if not isinstance(data, dict) or _too_deep(data):
            return None
        json.dumps(data, ensure_ascii=False).encode()  # a lone surrogate could not be sent to the browser
    except (ValueError, RecursionError):
        return None
    if isinstance(data.get("load_error"), str) and data["load_error"]:
        return {"load_error": data["load_error"][:300], "not_run": data.get("not_run") is True, "cases": []}
    cases = data.get("cases")
    if data.get("load_error", "") is not None or not isinstance(cases, list) or len(cases) != n_cases:
        return None
    return {"load_error": None, "not_run": False, "cases": cases} if all(map(_is_case, cases)) else None


def _failed(message: str) -> dict:
    return {"load_error": f"RunnerError: {message}", "killed": False, "not_run": False, "cases": []}


def run_cases(
    code: str,
    fn: str,
    cases: list[dict],
    ref_code: str | None = None,
    case_timeout: float = 2.0,
    wall: float | None = None,
) -> dict:
    """Returns {"load_error": str|None, "cases": [{ok, error, got, expected, ms}], "killed": bool, "not_run": bool}.

    ``load_error`` None means there is one entry per case. ``not_run``: the child could not be locked, so no submitted
    line ran. Callers must never count either as a pass.
    """
    req = {"code": code, "fn": fn, "cases": cases, "ref_code": ref_code, "case_timeout": case_timeout,
           "modules": sorted(ALLOWED_IMPORTS)}
    with subprocess.Popen(  # noqa: S603
        [sys.executable, "-I", str(RUNNER)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={}, cwd="/tmp",
    ) as proc:
        try:
            out, err = _exchange(proc, json.dumps(req).encode(), min(WALL_SECONDS, wall or WALL_SECONDS))
        except TimeoutError:
            return {"load_error": None, "killed": True, "not_run": False, "cases": [
                {"ok": False, "error": "Timeout", "got": None, "expected": None, "ms": 0} for _ in cases]}
        except _Stopped as why:
            return _failed(str(why))
        finally:
            proc.kill()
    if proc.returncode or not out:
        tail = err.decode(errors="replace").strip().splitlines()[-1:]
        return _failed(tail[0][:160] if tail else "no output")
    data = _answer(out, len(cases))
    return {**data, "killed": False} if data else _failed("the answer could not be read")
