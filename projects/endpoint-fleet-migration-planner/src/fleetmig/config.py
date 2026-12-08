"""Version-controlled fleet configuration, a pull request against it, and drift detection."""

from __future__ import annotations

import copy
import hashlib
import json

from . import osq

COMMITTED: list[dict] = [
    {"name": "disk-encryption-mac-linux", "platforms": ["macos", "linux"], "interval": 3600, "critical": True,
     "query": "SELECT 1 FROM disk_encryption WHERE encrypted = 1;", "resolution": "Turn on FileVault or LUKS and re-check."},
    {"name": "disk-encryption-windows", "platforms": ["windows"], "interval": 3600, "critical": True,
     "query": "SELECT 1 FROM bitlocker_info WHERE protection_status = 1;", "resolution": "Turn on BitLocker from Settings."},
    {"name": "agent-current", "platforms": ["windows", "macos", "linux"], "interval": 3600, "critical": False,
     "query": "SELECT 1 FROM osquery_info WHERE version >= '1.30';", "resolution": "Restart the agent so it updates itself."},
    {"name": "os-supported", "platforms": ["macos"], "interval": 3600, "critical": False,
     "query": "SELECT 1 FROM os_version WHERE version >= '14.0';", "resolution": "Update macOS in System Settings."},
]

PROPOSED: list[dict] = [
    {"name": "hosts-file-unmodified", "platforms": ["windows", "macos", "linux"], "interval": 14400, "critical": False,
     "query": "SELECT 1 FROM file WHERE path = '/etc/hosts' AND size < 1000;", "resolution": "Contact IT if this keeps failing."},
    {"name": "disk-encryption-everywhere", "platforms": ["windows", "macos", "linux"], "interval": 600, "critical": True,
     "query": "SELECT 1 FROM disk_encryption WHERE encrypted = 1;", "resolution": ""},
    {"name": "no-stray-processes", "platforms": ["linux", "macos"], "interval": 300, "critical": False,
     "query": "SELECT * FROM processes;", "resolution": "n/a"},
]


def canon(p: dict) -> str:
    return json.dumps(p, sort_keys=True)


def digest(policies: list[dict]) -> str:
    return hashlib.sha256("\n".join(canon(p) for p in sorted(policies, key=lambda p: p["name"])).encode()).hexdigest()[:12]


def to_yaml(p: dict) -> str:
    plats = ", ".join(p["platforms"])
    return (f"name: {p['name']}\nplatforms: [{plats}]\ninterval: {p['interval']}\ncritical: {str(p['critical']).lower()}\n"
            f"query: {p['query']}\nresolution: {p['resolution']!r}\n")


def pull_request() -> dict:
    """What CI would run on a PR: lint every changed file, then the combined set."""
    files = []
    for p in PROPOSED:
        r = osq.lint(p)
        files.append({"name": p["name"], "yaml": to_yaml(p), **r})
    merged = len({p["name"] for p in COMMITTED + PROPOSED}) == len(COMMITTED) + len(PROPOSED)
    files_ok = all(f["ok"] for f in files)
    return {"files": files, "merge_allowed": files_ok and merged, "names_unique": merged,
            "base_digest": digest(COMMITTED), "head_digest": digest(COMMITTED + PROPOSED)}


def live_config() -> list[dict]:
    """What the fleet server holds after three out-of-band edits."""
    live = copy.deepcopy(COMMITTED)
    live[0]["interval"] = 60
    live[3]["query"] = "SELECT 1 FROM os_version WHERE version >= '12.0';"
    live.append({"name": "temp-debug-processes", "platforms": ["linux"], "interval": 300, "critical": False,
                 "query": "SELECT pid, name FROM processes WHERE name = 'orbit';", "resolution": "debug"})
    del live[2]
    return live


def drift(live: list[dict] | None = None) -> dict:
    live = live_config() if live is None else live
    want = {p["name"]: p for p in COMMITTED}
    have = {p["name"]: p for p in live}
    items, plan = [], []
    for n, p in want.items():
        if n not in have:
            items.append({"name": n, "kind": "missing", "detail": "in git, not on the server"})
            plan.append({"step": f"re-apply {n} from git", "reversible": True})
        elif canon(p) != canon(have[n]):
            diff = [k for k in p if p[k] != have[n].get(k)]
            items.append({"name": n, "kind": "changed", "detail": "fields differ: " + ", ".join(diff),
                          "git": {k: p[k] for k in diff}, "live": {k: have[n].get(k) for k in diff}})
            plan.append({"step": f"restore {n} fields {', '.join(diff)} from git", "reversible": True})
    for n in have:
        if n not in want:
            items.append({"name": n, "kind": "extra", "detail": "on the server, not in git"})
            plan.append({"step": f"export {n} to a PR if it should stay, otherwise delete it", "reversible": False})
    restore_ok = all(osq.lint(p)["ok"] for p in COMMITTED)
    return {"committed_digest": digest(COMMITTED), "live_digest": digest(live), "in_sync": not items, "items": items,
            "recovery_plan": plan, "recovery_checked": restore_ok}
