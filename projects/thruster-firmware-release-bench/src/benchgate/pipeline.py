"""The CI pipeline: build the changed targets, run regression tests, run the bench, decide."""

import ctypes
import shutil
import tempfile
from pathlib import Path

from .bench import run_bench
from .build import TARGETS, Builder, BuildError, read_sources

DEFAULTS = {"KP": 0.012, "KI": 0.06, "DUTY_SLEW_PER_S": 2.0, "ANTI_WINDUP": 1}
BOUNDS = {"KP": (0.001, 0.1), "KI": (0.005, 0.5), "DUTY_SLEW_PER_S": (0.5, 50.0), "ANTI_WINDUP": (0, 1)}
CHANGES = {
    "main": {"title": "main (no change)", "defines": {}, "edits": []},
    "throttle": {"title": "Faster throttle response", "defines": {"DUTY_SLEW_PER_S": 20.0}, "edits": []},
    "windup": {"title": "Cleanup: remove integrator clamp", "defines": {"ANTI_WINDUP": 0}, "edits": []},
    "quiet": {"title": "Softer integral gain for a quieter vehicle", "defines": {"KI": 0.02}, "edits": []},
    "frame": {"title": "Bump CAN frame version to 4", "defines": {},
              "edits": [("protocol.h", "FRAME_VERSION 3", "FRAME_VERSION 4")]},
    "battery": {"title": "Battery: start derating earlier", "defines": {},
                "edits": [("battery_mgmt.c", "cell_volts >= 3.4", "cell_volts >= 3.5"),
                          ("battery_mgmt.c", "/ 0.4;", "/ 0.5;")]},
}


def _call(path: Path, name: str, argtypes: list, restype, *args):
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "t.so"
        shutil.copy(path, copy)
        fn = getattr(ctypes.CDLL(str(copy)), name)
        fn.argtypes, fn.restype = argtypes, restype
        return fn(*args)


def regression_tests(built: dict) -> list[dict]:
    nav, battery = built["nav_filter"]["path"], built["battery_mgmt"]["path"]

    def derate(volts):
        return _call(battery, "pack_derate", [ctypes.c_double], ctypes.c_double, volts)

    def frame(version):
        return _call(nav, "frame_ok", [ctypes.c_uint8], ctypes.c_int, version)

    depth = _call(nav, "depth_filter", [ctypes.c_double] * 2, ctypes.c_double, 10.0, 20.0)
    checks = [
        ("nav_filter: accepts frames from the deployed mission computer (v3)", frame(3) == 1),
        ("nav_filter: depth filter smooths a jump", abs(depth - 12.0) < 1e-9),
        ("battery_mgmt: full power on a healthy pack", derate(3.8) == 1.0),
        ("battery_mgmt: zero power at cut-off voltage", derate(3.0) == 0.0),
    ]
    return [{"name": n, "passed": bool(ok)} for n, ok in checks]


def run_pipeline(builder: Builder, change: str, tune: dict | None = None) -> dict:
    spec = CHANGES[change]
    sources = read_sources()
    for name, old, new in spec["edits"]:
        sources[name] = sources[name].replace(old, new)
    params = {**DEFAULTS, **spec["defines"], **(tune or {})}
    for key, value in params.items():
        low, high = BOUNDS[key]
        if not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}")
    params["ANTI_WINDUP"] = int(params["ANTI_WINDUP"])
    result = {"change": change, "title": spec["title"], "params": params, "builds": [], "tests": [], "bench": None}
    built = {}
    try:
        for target in TARGETS:
            defines = None
            if target == "motor_ctrl":
                defines = {k: v for k, v in params.items() if v != DEFAULTS[k]}
            built[target] = builder.build(target, sources, defines)
    except BuildError as error:
        return {**result, "passed": False, "reasons": [f"Build failed: {error}"], "artifacts": {}}
    result["builds"] = [{k: v for k, v in b.items() if k != "path"} for b in built.values()]
    result["tests"] = regression_tests(built)
    result["bench"] = run_bench(built["motor_ctrl"]["path"])
    reasons = [t["name"] for t in result["tests"] if not t["passed"]]
    reasons += [
        f"Bench, {c['name']}: {c['value']} {c['unit']} (limit {c['limit']} {c['unit']})"
        for c in result["bench"]["cases"] if not c["passed"]
    ]
    artifacts = {n: {"path": b["path"], "sha256": b["sha256"]} for n, b in built.items()}
    return {**result, "passed": not reasons, "reasons": reasons, "artifacts": artifacts}
