"""Runs untrusted Python in a child interpreter: isolated mode, empty env, rlimits, wall timeout."""

import json
import subprocess
import sys
from pathlib import Path

RUNNER = Path(__file__).with_name("_runner.py")
WALL_SECONDS = 8.0


def run_cases(
    code: str,
    fn: str,
    cases: list[dict],
    ref_code: str | None = None,
    case_timeout: float = 2.0,
) -> dict:
    """Returns {"load_error": str|None, "cases": [{ok, error, got, expected, ms}], "killed": bool}."""
    req = {"code": code, "fn": fn, "cases": cases, "ref_code": ref_code, "case_timeout": case_timeout}
    try:
        proc = subprocess.run(  # noqa: S603
            [sys.executable, "-I", str(RUNNER)],
            input=json.dumps(req),
            capture_output=True,
            text=True,
            timeout=WALL_SECONDS,
            env={},
            cwd="/tmp",
        )
    except subprocess.TimeoutExpired:
        return {"load_error": None, "killed": True, "cases": [
            {"ok": False, "error": "Timeout", "got": None, "expected": None, "ms": 0} for _ in cases]}
    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        tail = (proc.stderr or "no output").strip().splitlines()[-1:]
        return {"load_error": f"RunnerError: {tail[0][:160] if tail else 'no output'}",
                "killed": False, "cases": []}
    data["killed"] = False
    return data
