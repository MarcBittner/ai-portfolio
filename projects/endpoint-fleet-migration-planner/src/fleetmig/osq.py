"""osquery policy checks and a dry-run on per-device sqlite databases (osquery is sqlite underneath)."""

from __future__ import annotations

import re
import sqlite3

from .data import FLEET
from .diagnose import diagnose

PLATFORMS = ("windows", "macos", "linux")

TABLES: dict[str, dict] = {
    "os_version": {"platforms": PLATFORMS, "cols": "name, version", "cost": 0},
    "system_info": {"platforms": PLATFORMS, "cols": "hostname, cpu_brand, physical_memory", "cost": 0},
    "osquery_info": {"platforms": PLATFORMS, "cols": "version", "cost": 0},
    "disk_encryption": {"platforms": ("macos", "linux"), "cols": "name, encrypted", "cost": 0},
    "bitlocker_info": {"platforms": ("windows",), "cols": "drive_letter, protection_status", "cost": 0},
    "programs": {"platforms": ("windows",), "cols": "name, version", "cost": 1},
    "apps": {"platforms": ("macos",), "cols": "name, bundle_version", "cost": 1},
    "deb_packages": {"platforms": ("linux",), "cols": "name, version", "cost": 1},
    "processes": {"platforms": PLATFORMS, "cols": "pid, name, path", "cost": 2},
    "file": {"platforms": PLATFORMS, "cols": "path, size", "cost": 3},
}
FORBIDDEN = re.compile(r"\b(attach|pragma|load_extension|insert|update|delete|drop|create|alter|replace)\b")
SECRET = re.compile(r"(enroll[_-]?secret|[A-Za-z0-9+/]{32,}={0,2})")
MIN_INTERVAL = {0: 300, 1: 900, 2: 3600, 3: 14400}


def issue(level: str, code: str, msg: str) -> dict:
    return {"level": level, "code": code, "msg": msg}


def tables_in(sql: str) -> list[str]:
    return re.findall(r"\b(?:from|join)\s+([a-z_][a-z0-9_]*)", sql.lower())


def lint(policy: dict) -> dict:
    """Static checks a reviewer would otherwise do by eye. Errors block the merge, warnings do not."""
    sql = (policy.get("query") or "").strip()
    low = sql.lower().rstrip(";").strip()
    plats = policy.get("platforms") or list(PLATFORMS)
    out: list[dict] = []
    if not low.startswith("select"):
        out.append(issue("error", "not-select", "a policy query must be a single SELECT"))
    if ";" in low or FORBIDDEN.search(low):
        out.append(issue("error", "forbidden", "multiple statements or a write/attach/pragma keyword"))
    bad_plat = [p for p in plats if p not in PLATFORMS]
    if bad_plat:
        out.append(issue("error", "platform", f"unknown platform {', '.join(bad_plat)}"))
    tabs = tables_in(low)
    if not tabs:
        out.append(issue("error", "no-table", "no table found after FROM"))
    worst = 0
    for t in tabs:
        info = TABLES.get(t)
        if not info:
            out.append(issue("error", "unknown-table", f"`{t}` is not a table in this osquery build"))
            continue
        worst = max(worst, info["cost"])
        missing = [p for p in plats if p not in info["platforms"] and p in PLATFORMS]
        if missing:
            out.append(issue("error", "platform-table", f"`{t}` does not exist on {', '.join(missing)}; "
                             f"it exists on {', '.join(info['platforms'])}. Target those platforms or split the policy"))
    if "file" in tabs and not re.search(r"\bpath\s*(=|like)", low):
        out.append(issue("error", "unbounded-file", "`file` needs a `path =` or `path LIKE` constraint, otherwise it walks the disk"))
    if "processes" in tabs and " where " not in f" {low} ":
        out.append(issue("warn", "unfiltered-processes", "`processes` without WHERE returns every process on every check-in"))
    if re.search(r"select\s+\*", low) and worst >= 2:
        out.append(issue("warn", "select-star", "SELECT * on an expensive table; name the columns"))
    interval = int(policy.get("interval", 3600))
    need = MIN_INTERVAL[worst]
    if interval < need:
        out.append(issue("error", "interval", f"interval {interval}s is below the {need}s floor for a cost-{worst} table"))
    if not policy.get("resolution"):
        out.append(issue("warn", "no-resolution", "no resolution text: the employee sees a failing policy with no next step"))
    if SECRET.search(sql) or SECRET.search(policy.get("resolution", "")):
        out.append(issue("error", "secret", "config looks like it contains a secret or token"))
    errs = sum(1 for i in out if i["level"] == "error")
    return {"name": policy.get("name", ""), "ok": errs == 0, "errors": errs, "warnings": len(out) - errs, "issues": out}


def device_db(d: dict) -> sqlite3.Connection:
    """Tables a device would answer with; tables from another platform simply do not exist."""
    c = sqlite3.connect(":memory:")
    c.execute("create table os_version(name, version)")
    c.execute("insert into os_version values (?,?)", (d["os"], d["os_version"]))
    c.execute("create table system_info(hostname, cpu_brand, physical_memory)")
    c.execute("insert into system_info values (?,?,?)", (d["host"], "x86", 16 * 2**30))
    c.execute("create table osquery_info(version)")
    c.execute("insert into osquery_info values (?)", (d["agent_version"],))
    c.execute("create table processes(pid, name, path)")
    c.execute("insert into processes values (1, 'init', '/sbin/init'), (412, 'orbit', '/opt/orbit/orbit')")
    c.execute("create table file(path, size)")
    c.execute("insert into file values ('/etc/hosts', 220)")
    if d["os"] == "windows":
        c.execute("create table bitlocker_info(drive_letter, protection_status)")
        c.execute("insert into bitlocker_info values ('C:', ?)", (1 if d["encrypted"] else 0,))
        c.execute("create table programs(name, version)")
        c.execute("insert into programs values ('Fleet osquery', ?)", (d["agent_version"],))
    else:
        c.execute("create table disk_encryption(name, encrypted)")
        c.execute("insert into disk_encryption values ('/dev/disk1', ?)", (1 if d["encrypted"] else 0,))
        if d["os"] == "macos":
            c.execute("create table apps(name, bundle_version)")
            c.execute("insert into apps values ('Fleet Desktop', ?)", (d["agent_version"],))
        else:
            c.execute("create table deb_packages(name, version)")
            c.execute("insert into deb_packages values ('fleet-osquery', ?)", (d["agent_version"],))
    return c


def dry_run(policy: dict, devices: list[dict] | None = None) -> dict:
    """Run a policy on every targeted device. A policy passes when the query returns a row.
    A device that cannot answer (no such table, or no data because the agent is not reporting) is
    counted apart from a device that answered and failed."""
    plats = policy.get("platforms") or list(PLATFORMS)
    sql = policy["query"].strip().rstrip(";")
    rows: dict[str, dict] = {p: {"pass": 0, "fail": 0, "cannot_evaluate": 0, "no_data": 0} for p in plats}
    sample: dict[str, list[str]] = {"fail": [], "cannot_evaluate": [], "no_data": []}
    for d in devices or FLEET:
        if d["os"] not in plats or not d["in_inventory"]:
            continue
        cell = rows[d["os"]]
        if diagnose(d)["cause"] in ("pending_migration", "enroll_secret_rejected", "tls_inspection", "agent_stopped", "expected_offline"):
            cell["no_data"] += 1
            if len(sample["no_data"]) < 4:
                sample["no_data"].append(d["id"])
            continue
        conn = device_db(d)
        try:
            ok = conn.execute(sql).fetchone() is not None
        except sqlite3.Error:
            cell["cannot_evaluate"] += 1
            if len(sample["cannot_evaluate"]) < 4:
                sample["cannot_evaluate"].append(d["id"])
            continue
        finally:
            conn.close()
        cell["pass" if ok else "fail"] += 1
        if not ok and len(sample["fail"]) < 4:
            sample["fail"].append(d["id"])
    tot = {k: sum(r[k] for r in rows.values()) for k in ("pass", "fail", "cannot_evaluate", "no_data")}
    answered = tot["pass"] + tot["fail"]
    return {"by_os": rows, "total": tot, "answered": answered,
            "pass_pct": round(100 * tot["pass"] / answered, 1) if answered else None, "examples": sample}
