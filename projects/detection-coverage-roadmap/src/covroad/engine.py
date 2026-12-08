"""Detections as code: validate, compile to SQL, replay, and apply the quality gate."""

import json
import sqlite3
from pathlib import Path

from . import data

OPS = {"eq": "=", "neq": "!=", "in": "IN", "not_in": "NOT IN", "gte": ">="}
NOISE_CAP = 3
RULE_DIR = Path(__file__).parent / "detections"
SEVERITIES = ("low", "medium", "high", "critical")


def load_rules() -> dict:
    return {r["id"]: r for r in (json.loads(p.read_text()) for p in sorted(RULE_DIR.glob("*.json")))}


def schema_errors(rule: dict) -> list[str]:
    errors = []
    if rule.get("technique") not in data.BY_ID:
        errors.append("unknown technique")
    if rule.get("source") not in data.SOURCES:
        errors.append("unknown source")
    where = rule.get("where")
    if not isinstance(where, list) or not where or len(where) > 8:
        return errors + ["'where' must be a list of 1 to 8 conditions"]
    for c in where:
        if not isinstance(c, dict) or c.get("op") not in OPS or not isinstance(c.get("field"), str):
            errors.append(f"bad condition {json.dumps(c)[:80]}")
            continue
        v = c.get("value")
        values = v if c["op"] in ("in", "not_in") else [v]
        if not isinstance(values, list) or not values or not all(isinstance(x, str | int) for x in values):
            errors.append(f"bad value for {c['field']}")
    if rule.get("group_by") not in data.FIELDS:
        errors.append("group_by must be a known field")
    for key, low, high in (("count_gte", 1, 100), ("window_min", 1, 1440)):
        if not isinstance(rule.get(key), int) or not low <= rule[key] <= high:
            errors.append(f"{key} must be a whole number from {low} to {high}")
    return errors


def compile_sql(rule: dict) -> tuple[str, list]:
    """Only call on a rule with no schema or field errors: field names are interpolated."""
    clauses, params = ["source = ?"], [rule["source"]]
    for c in rule["where"]:
        if c["field"] not in data.FIELDS:
            raise ValueError("unknown field")
        if c["op"] in ("in", "not_in"):
            clauses.append(f"{c['field']} {OPS[c['op']]} ({','.join('?' * len(c['value']))})")
            params += c["value"]
        else:
            clauses.append(f"{c['field']} {OPS[c['op']]} ?")
            params.append(c["value"])
    group = rule["group_by"]
    if group not in data.FIELDS:
        raise ValueError("unknown field")
    sql = (
        f"SELECT grp, ts, n FROM (\n  SELECT {group} AS grp, ts, COUNT(*) OVER (\n    PARTITION BY {group} ORDER BY ts"
        f" RANGE BETWEEN {int(rule['window_min']) * 60} PRECEDING AND CURRENT ROW) AS n\n  FROM events\n  WHERE "
        + "\n    AND ".join(clauses)
        + f"\n) WHERE n >= {int(rule['count_gte'])} ORDER BY ts"
    )
    return sql, params


def shown_sql(rule: dict) -> str:
    sql, params = compile_sql(rule)
    parts = sql.split("?")
    out = parts[0]
    for value, rest in zip(params, parts[1:], strict=True):
        out += (str(value) if isinstance(value, int) else "'" + value.replace("'", "''") + "'") + rest
    return out


def run(rule: dict, events: list[dict]) -> list[dict]:
    """Alerts, one per group value per window."""
    db = sqlite3.connect(":memory:")
    cols = ["source", "ts", *data.FIELDS]
    db.execute(f"CREATE TABLE events ({', '.join(cols)})")
    db.executemany(f"INSERT INTO events VALUES ({','.join('?' * len(cols))})", [[e[c] for c in cols] for e in events])
    sql, params = compile_sql(rule)
    alerts, last = [], {}
    for grp, ts, n in db.execute(sql, params):
        if grp not in last or ts - last[grp] > rule["window_min"] * 60:
            alerts.append({"group": grp, "ts": ts, "count": n})
            last[grp] = ts
    db.close()
    return alerts


def detect_minutes(rule: dict, events: list[dict]) -> float | None:
    """Modelled time to detect: first attack event to the first scheduled run that can see the matching row."""
    alerts = run(rule, events)
    if not alerts:
        return None
    first = min(e["ts"] for e in events)
    visible = alerts[0]["ts"] + data.SOURCES[rule["source"]][5] * 60
    tick = max(int(rule.get("schedule_min", 5)), 1) * 60
    return round((-(-visible // tick) * tick - first) / 60, 1)


def gate(rule: dict, statuses: dict) -> dict:
    """The bar every detection must clear before it can be merged. Returns checks and the SQL."""
    checks = []

    def check(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        return ok

    errors = schema_errors(rule)
    if not check("Rule schema", not errors, "; ".join(errors) or "valid"):
        return {"passed": False, "checks": checks, "sql": ""}
    source = rule["source"]
    title, status, fields = data.SOURCES[source][0], statuses[source], data.SOURCES[source][7]
    expected = data.BY_ID[rule["technique"]]["source"]
    ready = check("Telemetry ready", status == "ready" and source == expected,
                  f"{title}: {status}" if source == expected else f"this technique is only visible in {expected}")
    used = {c["field"] for c in rule["where"]} | {rule["group_by"]}
    unknown = sorted(used - set(fields)) if ready else sorted(used - set(data.FIELDS))
    known = check("Fields exist in the source", not unknown, "missing: " + ", ".join(unknown) if unknown else ", ".join(sorted(used)))
    brittle = [f"{c['field']} = {c['value']}" for c in rule["where"] if c["field"] in data.INDICATOR_FIELDS and c["op"] in ("eq", "in")]
    check("Behaviour, not a named indicator", not brittle, "pins " + "; ".join(brittle) if brittle else "no actor or address pinned")
    runbook = rule.get("runbook")
    owned = bool(rule.get("owner")) and rule.get("severity") in SEVERITIES and isinstance(runbook, list) and len(runbook) >= 2
    check("Owner, severity, runbook", owned, f"{rule.get('owner')}, {rule.get('severity')}" if owned else "needs owner, severity and 2+ runbook steps")
    sql = ""
    if ready and known:
        sql = shown_sql(rule)
        for variant, name in (("attack", "Fires on the emulated attack"), ("evasion", "Fires on the evasion variant")):
            mins = detect_minutes(rule, data.emulation_events(rule["technique"], variant))
            check(name, mins is not None, f"detected in {mins} min" if mins is not None else "no alert")
        noise = run(rule, data.baseline_events())
        check("Quiet on a normal day", len(noise) <= NOISE_CAP, f"{len(noise)} alerts on benign traffic (cap {NOISE_CAP})")
    return {"passed": bool(sql) and all(c["ok"] for c in checks), "checks": checks, "sql": sql}


def coverage(rules: dict, statuses: dict) -> list[dict]:
    """Purple-team pass: a technique counts only if a merged rule actually fires on the emulation."""
    baseline = data.baseline_events()
    rows = []
    for t in data.TECHNIQUES:
        mine = [r for r in rules.values() if r["technique"] == t["id"]]
        state, mins, noise, rule_id = ("blind" if statuses[t["source"]] != "ready" else "gap"), None, 0, None
        for r in mine:
            rule_id = r["id"]
            if statuses[r["source"]] != "ready" or schema_errors(r):
                continue
            mins = detect_minutes(r, data.emulation_events(t["id"]))
            noise = len(run(r, baseline))
            state = "broken" if mins is None else "noisy" if noise > NOISE_CAP else "validated"
            if state == "validated":
                break
        rows.append({"technique": t["id"], "name": t["name"], "tactic": t["tactic"], "source": t["source"], "weight": t["weight"],
                     "domain": data.SOURCES[t["source"]][1], "rule": rule_id, "claimed": bool(mine), "state": state, "mttd_min": mins, "noise": noise})
    return rows


def summary(rows: list[dict]) -> dict:
    total = sum(r["weight"] for r in rows)
    valid = [r for r in rows if r["state"] == "validated"]
    times = sorted(r["mttd_min"] for r in valid)
    mid = len(times) // 2
    return {"techniques": len(rows), "claimed": sum(r["claimed"] for r in rows), "validated": len(valid),
            "weighted_pct": round(100 * sum(r["weight"] for r in valid) / total),
            "median_mttd_min": (times[mid] if len(times) % 2 else round((times[mid - 1] + times[mid]) / 2, 1)) if times else None,
            "noise_per_day": sum(r["noise"] for r in rows)}
