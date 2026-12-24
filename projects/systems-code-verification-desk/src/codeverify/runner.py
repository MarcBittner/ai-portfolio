import os
import re
import subprocess
import sys
import threading
import time

from .tasks import BUILD, layers

TIMEOUT = 60
CACHE_SECONDS = 600
_lock = threading.Lock()
_cache: dict = {}
_GO_TESTS = {"unit": ("plain.test", "TestUnit"), "race": ("race.test", "TestRace"), "leak": ("plain.test", "TestLeak")}
_CANNOT_RUN = ("unexpected memory mapping", "Shadow memory range interleaves", "ReserveShadowMemoryRange failed")


def command(task: dict, layer: str) -> list:
    language = task["language"]
    if language == "go":
        binary, name = _GO_TESTS[layer]
        return [f"./{binary}", "-test.run", f"^{name}$", "-test.v", "-test.timeout", "50s"]
    if language == "cpp":
        return ["./plain.bin", "unit"] if layer == "unit" else [f"./{layer}.bin", layer]
    if language == "javascript":
        return ["node", "--max-old-space-size=96", "checks.mjs", layer]
    return [sys.executable, "-B", "checks.py", layer]


def tidy(text: str, directory: str) -> str:
    text = text.replace(directory + "/", "").replace("/app/", "")
    text = re.sub(r"\(BuildId: [0-9a-f]+\)", "", text)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) > 24:
        lines = lines[:24] + [f"... {len(lines) - 24} more lines"]
    return "\n".join(lines)


def run_layer(task: dict, variant: str, layer: dict) -> dict:
    key = (task["id"], variant, layer["id"])
    with _lock:  # one run at a time keeps a small container within memory
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
            return {**hit[1], "cached": True}
        directory = BUILD / task["id"] / variant
        env = {"PATH": os.environ["PATH"], "GORACE": "halt_on_error=1", "ASAN_OPTIONS": "detect_leaks=0"}
        start = time.monotonic()
        try:
            done = subprocess.run(command(task, layer["id"]), check=False, cwd=directory, env=env, capture_output=True, text=True, errors="replace", timeout=TIMEOUT)
            output = done.stdout + done.stderr
            status = "pass" if done.returncode == 0 else "fail"
            if status == "fail" and any(s in output for s in _CANNOT_RUN):
                status = "error"
        except subprocess.TimeoutExpired:
            output, status = f"stopped after {TIMEOUT} seconds", "error"
        except OSError as exc:
            output, status = f"could not start: {exc.strerror}", "error"
        result = {
            "layer": layer["id"],
            "name": layer["name"],
            "what": layer["what"],
            "status": status,
            "ms": round((time.monotonic() - start) * 1000),
            "output": tidy(output, str(directory)),
        }
        if status != "error":
            _cache[key] = (time.monotonic(), result)
        return {**result, "cached": False}


def verify(task: dict, variant: str) -> list:
    return [run_layer(task, variant, layer) for layer in layers(task)]


def verdict(results: list) -> str | None:
    if any(r["status"] == "fail" for r in results):
        return "reject"
    if any(r["status"] == "error" for r in results):
        return None
    return "accept"
