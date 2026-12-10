"""A rule is a JSON file. It is validated, compiled to parameterised SQL, correlated over a time window,
and tested by the events written beside it."""

import copy
import json
from pathlib import Path

from . import pipeline, telemetry

FIELDS = [c for c in pipeline.COLUMNS if c not in ("id", "minute", "class", "source")]
OPS = {"eq": '"{f}" = ?', "ne": '"{f}" != ?', "contains": 'instr(lower("{f}"), lower(?)) > 0', "gt": '"{f}" > ?', "in": '"{f}" IN ({q})'}
GROUPS = ["id", "user", "host", "src_ip"]
RULES = {p.stem: json.loads(p.read_text()) for p in sorted((Path(__file__).parent / "rules").glob("*.json"))}

TECHNIQUES = {
    "T1110.003": ("Password spraying", "Credential access"),
    "T1059.001": ("PowerShell", "Execution"),
    "T1003.001": ("LSASS memory dump", "Credential access"),
    "T1071.004": ("DNS command and control", "Command and control"),
    "T1021.002": ("SMB admin shares", "Lateral movement"),
    "T1098.001": ("Additional cloud credentials", "Persistence"),
    "T1562.008": ("Disable cloud logs", "Defense evasion"),
}

CHANGES = {
    "skip_deploy_tool": {"label": "Stop alerting on the software-deploy tool", "rule": "encoded_powershell", "add": {"field": "parent", "op": "ne", "value": "ccmexec.exe"}},
    "servers_only": {"label": "Only alert on PowerShell on servers", "rule": "encoded_powershell", "add": {"field": "asset_tier", "op": "eq", "value": "server"}},
    "higher_threshold": {"label": "Raise the spray threshold to 10 accounts", "rule": "password_spray", "set": {"min_count": 10}},
}


def validate(rule: dict) -> list[str]:
    p = []
    if rule.get("event_class") not in pipeline.CLASS_NAMES:
        p.append(f"unknown event class {rule.get('event_class')!r}")
    if rule.get("technique") not in TECHNIQUES:
        p.append(f"unknown ATT&CK technique {rule.get('technique')!r}")
    where = rule.get("where")
    if not isinstance(where, list) or not 1 <= len(where) <= 6:
        return p + ["where must hold 1 to 6 conditions"]
    for c in where:
        if not isinstance(c, dict) or c.get("field") not in FIELDS:
            p.append(f"field not in the schema: {c.get('field') if isinstance(c, dict) else c!r}")
        elif c.get("op") not in OPS:
            p.append(f"operator not allowed: {c.get('op')!r}")
        elif c["op"] == "in":
            v = c.get("value")
            if not (isinstance(v, list) and 0 < len(v) <= 10 and all(isinstance(x, (str, int)) for x in v)):
                p.append("'in' needs a list of 1 to 10 values")
        elif not isinstance(c.get("value"), (str, int)):
            p.append(f"{c['field']}: value must be text or a number")
    if rule.get("group_by") not in GROUPS:
        p.append("group_by must be one of " + ", ".join(GROUPS))
    if rule.get("distinct_field") not in (None, *FIELDS):
        p.append("distinct_field is not in the schema")
    n, w = rule.get("min_count"), rule.get("window_min")
    if not isinstance(n, int) or not 1 <= n <= 100:
        p.append("min_count must be 1 to 100")
    if not isinstance(w, int) or not 1 <= w <= 1440:
        p.append("window_min must be 1 to 1440")
    return p


def compile_sql(rule: dict) -> tuple[str, list]:
    clauses, params = ['"class" = ?'], [rule["event_class"]]
    for c in rule["where"]:
        values = c["value"] if c["op"] == "in" else [c["value"]]
        clauses.append(OPS[c["op"]].format(f=c["field"], q=",".join("?" * len(values))))
        params += values
    cols = ", ".join(f'"{c}"' for c in pipeline.COLUMNS)
    return f"SELECT {cols} FROM events\nWHERE " + "\n  AND ".join(clauses) + '\nORDER BY "minute"', params


def match(rule: dict, db) -> list[dict]:
    """One alert per group the first time the threshold is met inside the window."""
    sql, params = compile_sql(rule)
    groups: dict = {}
    for row in db.execute(sql, params):
        e = dict(zip(pipeline.COLUMNS, row, strict=True))
        groups.setdefault(e[rule["group_by"]], []).append(e)
    alerts = []
    distinct = rule.get("distinct_field")
    for key, rows in groups.items():
        for i, first in enumerate(rows):
            inside = [e for e in rows[i:] if e["minute"] - first["minute"] <= rule["window_min"]]
            size = len({e[distinct] for e in inside}) if distinct else len(inside)
            if size >= rule["min_count"]:
                alerts.append(
                    {
                        "rule": rule["id"],
                        "title": rule["title"],
                        "technique": rule["technique"],
                        "severity": rule["severity"],
                        "group": str(key),
                        "minute": first["minute"],
                        "events": [e["id"] for e in inside],
                    }
                )
                break
    return alerts


def unit_tests(rule: dict, tests: list[dict]) -> list[dict]:
    out = []
    for t in tests:
        events = [pipeline.enrich({**dict.fromkeys(pipeline.COLUMNS, ""), "query_len": 0, "bytes_out": 0, "dst_port": 0, **ev, "id": f"t{i}", "minute": i % 5}) for i, ev in enumerate(t["events"])]
        fired = bool(match(rule, pipeline.database(events)))
        out.append({"name": t["name"], "ok": fired == t["expect"]})
    return out


def rules_for(changes: list[str], added: dict) -> dict:
    rules = copy.deepcopy(RULES)
    rules.update(copy.deepcopy(added))
    for cid in changes:
        ch = CHANGES[cid]
        r = rules[ch["rule"]]
        if "add" in ch:
            r["where"].append(ch["add"])
        r.update(ch.get("set", {}))
    return rules


def replay(rules: dict) -> dict:
    raw = telemetry.day()
    truth = {_raw_id(i["raw"]): i["truth"] for i in raw}
    events, dead = pipeline.run(raw)
    db = pipeline.database(events)
    alerts = sorted((a for r in rules.values() for a in match(r, db)), key=lambda a: a["minute"])
    for a in alerts:
        a["real"] = any(truth.get(i) == a["technique"] for i in a["events"])
    caught = {a["technique"] for a in alerts if a["real"]}
    ruled = {r["technique"] for r in rules.values()}
    coverage = [{"technique": t, "name": n, "tactic": tac, "state": "proven" if t in caught else "rule missed it" if t in ruled else "no rule"} for t, (n, tac) in TECHNIQUES.items()]
    return {"events": len(events), "dead_letter": len(dead), "alerts": alerts, "false_alerts": sum(not a["real"] for a in alerts), "caught": sorted(caught), "coverage": coverage}


def _raw_id(r: dict) -> str:
    return r.get("event_id") or r.get("uid") or r.get("eventID") or r.get("uuid")


def ci(rule: dict, tests: list[dict], before: dict, noise_must_fall: bool) -> dict:
    """The checks a pull request runs before a reviewer can merge it. `before` is the current rule set."""
    problems = validate(rule)
    checks = [{"check": "Rule matches the schema", "ok": not problems, "detail": "; ".join(problems) or "fields, operators and technique are known"}]
    if problems:
        return {"pass": False, "checks": checks}
    results = unit_tests(rule, tests)
    failed = [t["name"] for t in results if not t["ok"]]
    checks.append({"check": "Unit tests", "ok": not failed, "detail": "failed: " + "; ".join(failed) if failed else f"{len(results)} of {len(results)} pass"})
    old, new = replay(before), replay({**before, rule["id"]: rule})
    lost = sorted(set(old["caught"]) - set(new["caught"]))
    checks.append({"check": "No attack stops alerting", "ok": not lost, "detail": "lost: " + ", ".join(lost) if lost else f"{len(new['caught'])} techniques caught on replay"})
    delta = new["false_alerts"] - old["false_alerts"]
    ok = delta < 0 if noise_must_fall else delta <= 0 and rule["technique"] in new["caught"]
    detail = f"false alerts {old['false_alerts']} to {new['false_alerts']}"
    if not noise_must_fall:
        detail += f"; {rule['technique']} {'caught' if rule['technique'] in new['caught'] else 'NOT caught'} on replay"
    checks.append({"check": "Noise goes down" if noise_must_fall else "Catches the technique without new noise", "ok": ok, "detail": detail})
    return {"pass": all(c["ok"] for c in checks), "checks": checks}
