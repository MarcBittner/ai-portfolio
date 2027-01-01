"""Runs the two builds of the same C++: native with the compiler's checks, and the committed WebAssembly in node."""

import json
import shutil
import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src/silentsensor/static"
SETUP = json.loads((STATIC / "data/setup.json").read_text())
CASES = json.loads((STATIC / "data/cases.json").read_text())
KINDS = ("silent", "returns", "frozen", "late", "good")


def value(section: str, name: str) -> int:
    return SETUP[section][name]["value"]


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=240, cwd=ROOT, **kwargs)


def node() -> str | None:
    return shutil.which("node")


def case_lines() -> str:
    return "".join(
        f"{KINDS.index(c['kind'])} {c['fault_height_mm']} {c['fault_ms']} {c['load_g']} {c['gust_seed']} "
        f"{c['line_seed']}\n"
        for c in CASES["cases"]
    )


@cache
def browser_run(wait: int) -> list[dict]:
    result = run([node(), "tests/run_wasm.mjs", str(wait)])
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)
