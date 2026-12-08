"""Detection rule: JSON -> validated -> SQL -> executed on a replay -> scored against the answer key."""

import copy
import json
import sqlite3

from detlab.telemetry import SOURCES, Replay

FIELDS = ("actor", "ip", "asn", "tenant", "action", "outcome", "bytes", "role", "target")
NUMERIC = ("bytes",)
DENIED = {"payload": "payload holds request content (PII), detections may not read it",
          "truth": "answer-key column", "decoy": "answer-key column", "id": "not a telemetry field", "ts": "use window_s"}
OPS = {"eq": "=", "ne": "!=", "gte": ">=", "lte": "<=", "in": "IN", "not_in": "NOT IN"}
MAX_ALERTS_PER_DAY = 25
MIN_WINDOW, MAX_WINDOW = 60, 86400


def validate(rule) -> list[str]:
    """Violations; an empty list means the rule may run."""
    if not isinstance(rule, dict):
        return ["rule must be a JSON object"]
    v: list[str] = []
    if rule.get("source") not in SOURCES:
        v.append(f"unknown source {rule.get('source')!r}; allowed: {', '.join(SOURCES)}")
    where = rule.get("where", [])
    if not isinstance(where, list):
        return v + ["where must be a list"]
    for c in where:
        if not isinstance(c, dict):
            v.append("each where clause must be an object")
            continue
        f, op, val = c.get("field"), c.get("op"), c.get("value")
        if f in DENIED:
            v.append(f"field {f!r} refused: {DENIED[f]}")
        elif f not in FIELDS:
            v.append(f"unknown field {f!r}")
        if op not in OPS:
            v.append(f"unknown operator {op!r}")
        elif op in ("in", "not_in") and not (isinstance(val, list) and val and all(isinstance(x, str | int) for x in val)):
            v.append(f"{op} needs a non-empty list")
        elif op not in ("in", "not_in") and not isinstance(val, str | int | float):
            v.append(f"{op} needs a single value")
        elif f in NUMERIC and op not in ("in", "not_in") and not isinstance(val, int | float):
            v.append(f"{f} compares with a number")
    g = rule.get("group_by")
    if g not in FIELDS:
        v.append(f"group_by must be one of {', '.join(FIELDS)}")
    w, n = rule.get("window_s"), rule.get("min_count")
    if not isinstance(w, int) or isinstance(w, bool) or not MIN_WINDOW <= w <= MAX_WINDOW:
        v.append(f"window_s must be an integer {MIN_WINDOW}-{MAX_WINDOW}")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 100000:
        v.append("min_count must be an integer 1-100000")
    for k in ("min_distinct", "min_sum"):
        s = rule.get(k)
        if s is None:
            continue
        if not isinstance(s, dict) or s.get("field") not in FIELDS or not isinstance(s.get("n"), int | float):
            v.append(f"{k} needs {{field, n}} with an allowed field")
        elif k == "min_sum" and s["field"] not in NUMERIC:
            v.append("min_sum applies to bytes")
    if not v and not where and (rule["min_count"] < 10) and not rule.get("min_distinct") and not rule.get("min_sum"):
        v.append("unbounded: no filter and a threshold under 10 matches ordinary traffic")
    return v


def normalise(rule: dict) -> dict:
    r = copy.deepcopy(rule)
    r.setdefault("where", [])
    r.setdefault("min_distinct", None)
    r.setdefault("min_sum", None)
    return {k: r.get(k) for k in ("source", "where", "group_by", "window_s", "min_count", "min_distinct", "min_sum")}


def compile_sql(rule: dict) -> tuple[str, list]:
    rule = normalise(rule)
    params: list = [rule["source"]]
    clauses = ["source = ?"]
    for c in rule["where"]:
        op = OPS[c["op"]]
        if c["op"] in ("in", "not_in"):
            clauses.append(f"{c['field']} {op} ({','.join('?' * len(c['value']))})")
            params += list(c["value"])
        else:
            clauses.append(f"{c['field']} {op} ?")
            params.append(c["value"])
    g, w = rule["group_by"], rule["window_s"]
    having = ["COUNT(*) >= ?"]
    hp: list = [rule["min_count"]]
    if rule["min_distinct"]:
        having.append(f"COUNT(DISTINCT {rule['min_distinct']['field']}) >= ?")
        hp.append(rule["min_distinct"]["n"])
    if rule["min_sum"]:
        having.append(f"SUM({rule['min_sum']['field']}) >= ?")
        hp.append(rule["min_sum"]["n"])
    sql = (f"SELECT {g} AS entity, ts / {w} AS bucket, COUNT(*) AS n, "
           f"COUNT(DISTINCT {rule['min_distinct']['field'] if rule['min_distinct'] else 'actor'}) AS d, "
           f"SUM(bytes) AS b, MIN(ts) AS t0, GROUP_CONCAT(id) AS ids FROM events WHERE {' AND '.join(clauses)} "
           f"GROUP BY {g}, ts / {w} HAVING {' AND '.join(having)} ORDER BY t0")
    return sql, params + hp


def show_sql(rule: dict) -> str:
    sql, params = compile_sql(rule)
    out, it = [], iter(params)
    for part in sql.split("?"):
        out.append(part)
        try:
            x = next(it)
            out.append(repr(x) if not isinstance(x, str) else "'" + x.replace("'", "''") + "'")
        except StopIteration:
            pass
    return "".join(out).replace(" FROM", "\nFROM").replace(" WHERE", "\nWHERE").replace(" GROUP BY", "\nGROUP BY") \
        .replace(" HAVING", "\nHAVING")


def run(rule: dict, rp: Replay) -> list[dict]:
    sql, params = compile_sql(rule)
    cur: sqlite3.Cursor = rp.con.execute(sql, params)
    alerts = []
    for entity, bucket, n, d, b, t0, ids in cur:
        idl = [int(x) for x in ids.split(",")]
        truth = [rp.meta[i][0] for i in idl if rp.meta[i][0]]
        decoy = [rp.meta[i][1] for i in idl if rp.meta[i][1]]
        if len(truth) * 2 >= len(idl):
            verdict, tag = "attack", max(set(truth), key=truth.count)
        elif len(decoy) * 2 >= len(idl):
            verdict, tag = "decoy", max(set(decoy), key=decoy.count)
        else:
            verdict, tag = "noise", ""
        alerts.append({"entity": entity, "bucket": bucket, "t0": t0, "count": n, "distinct": d, "bytes": b or 0,
                       "events": idl, "verdict": verdict, "tag": tag, "incident": tag if verdict == "attack" else ""})
    return alerts


def backtest(rule: dict, rp: Replay, threat: str | None = None) -> dict:
    """Score against the answer key. Recall counts incidents of `threat` (all threats when None)."""
    alerts = run(rule, rp)
    tp = [a for a in alerts if a["verdict"] == "attack" and (threat is None or a["incident"].startswith(threat + "-"))]
    other = [a for a in alerts if a["verdict"] == "attack" and a not in tp]
    wanted = {k for k in rp.incidents if threat is None or k.startswith(threat + "-")}
    found = {a["incident"] for a in tp} & wanted
    scored = [a for a in alerts if a not in other]
    prec = len(tp) / len(scored) if scored else 0.0
    rec = len(found) / len(wanted) if wanted else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"alerts": len(alerts), "scored_alerts": len(scored), "true_positive": len(tp),
            "decoy_alerts": sum(a["verdict"] == "decoy" for a in scored),
            "noise_alerts": sum(a["verdict"] == "noise" for a in scored),
            "other_threat_alerts": len(other), "incidents": len(wanted), "found": len(found),
            "missed": sorted(wanted - found),
            "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
            "events_scanned": rp.con.execute("SELECT COUNT(*) FROM events WHERE source=?", (rule["source"],)).fetchone()[0],
            "alert_list": alerts}


def summary(bt: dict) -> dict:
    return {k: v for k, v in bt.items() if k != "alert_list"}


def parse(text: str) -> dict | None:
    """First JSON object in a model reply, or None."""
    i = text.find("{")
    while i != -1:
        depth = 0
        for j in range(i, len(text)):
            depth += (text[j] == "{") - (text[j] == "}")
            if depth == 0:
                try:
                    obj = json.loads(text[i:j + 1])
                    return obj if isinstance(obj, dict) else None
                except ValueError:
                    break
        i = text.find("{", i + 1)
    return None
