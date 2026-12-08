"""Onboard a new repository definition and time it from first view to first scored run."""

import re
import threading
import time
import uuid

from sandbox_lifecycle import repos, sandbox

NAME = re.compile(r"^[a-z][a-z0-9-]{2,30}$")
HOSTS = {"pkg-mirror.internal"}
MAX = {"mem_mb": 256, "cpu_s": 4, "wall_s": 10, "fsize_mb": 4}
DEFAULT = {"name": "billing-dashboard", "template": "dashboard-app", "mem_mb": 192, "cpu_s": 2, "wall_s": 6,
           "fsize_mb": 2, "network_allow": []}
_timers: dict[str, float] = {}
_lock = threading.Lock()


def start() -> dict:
    token = uuid.uuid4().hex[:8]
    with _lock:
        _timers[token] = time.monotonic()
        for k in list(_timers)[:-50]:
            del _timers[k]
    return {"token": token, "definition": DEFAULT}


def validate(defn: dict) -> list[str]:
    errs = []
    if not NAME.match(str(defn.get("name", ""))):
        errs.append("name: 3-31 chars, lowercase letters, digits and dashes")
    if defn.get("template") not in repos.TEMPLATES:
        errs.append(f"template: one of {', '.join(repos.TEMPLATES)}")
    for key, cap in MAX.items():
        v = defn.get(key)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 < v <= cap:
            errs.append(f"{key}: a number above 0 and at most {cap}")
    allow = defn.get("network_allow", [])
    if not isinstance(allow, list) or any(h not in HOSTS for h in allow):
        errs.append(f"network_allow: hosts must be in the approved set {sorted(HOSTS)}")
    return errs


def limits_of(defn: dict) -> sandbox.Limits:
    return sandbox.Limits(int(defn["mem_mb"]), int(defn["cpu_s"]), float(defn["wall_s"]), int(defn["fsize_mb"]))


def elapsed(token: str) -> float | None:
    with _lock:
        t0 = _timers.pop(token, None)
    return None if t0 is None else round(time.monotonic() - t0, 1)
