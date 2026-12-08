import sqlite3

from pilotdesk.data import TECHNIQUES

FIELDS = ["user", "host", "src_ip", "net", "action", "outcome", "process", "cmdline", "parent", "target", "self_target"]
GROUPS = ["user", "host", "src_ip"]
DISTINCT = ["user", "host", "src_ip", "target"]
OPS = ["eq", "ne", "in", "not_in", "contains"]
SOURCES = ["edr", "idp", "cloud"]
MAX_ALERTS_PER_DAY = 25


def validate(rule: dict) -> list[str]:
    p = []
    if rule.get("source") not in SOURCES:
        p.append(f"unknown source {rule.get('source')!r}")
    where = rule.get("where")
    if not isinstance(where, list) or len(where) > 8:
        return p + ["where must be a list of at most 8 conditions"]
    for c in where:
        if not isinstance(c, dict) or c.get("field") not in FIELDS:
            p.append(f"field {c.get('field') if isinstance(c, dict) else c!r} is not allowed")
        elif c.get("op") not in OPS:
            p.append(f"operator {c.get('op')!r} is not allowed")
        elif c["op"] in ("in", "not_in") and not (isinstance(c.get("value"), list) and 0 < len(c["value"]) <= 20):
            p.append(f"{c['field']}: {c['op']} needs a list of 1 to 20 values")
        elif c["op"] not in ("in", "not_in") and not isinstance(c.get("value"), (str, int)):
            p.append(f"{c['field']}: value must be a string or number")
    if rule.get("group_by") not in GROUPS:
        p.append("group_by must be one of " + ", ".join(GROUPS))
    w, n = rule.get("window_s"), rule.get("min_count")
    if not isinstance(w, int) or not 60 <= w <= 86400:
        p.append("window_s must be an integer from 60 to 86400")
    if not isinstance(n, int) or not 1 <= n <= 1000:
        p.append("min_count must be an integer from 1 to 1000")
    d = rule.get("distinct_field")
    if d is not None and d not in DISTINCT:
        p.append("distinct_field must be one of " + ", ".join(DISTINCT))
    md = rule.get("min_distinct", 1)
    if not isinstance(md, int) or not 1 <= md <= 1000:
        p.append("min_distinct must be an integer from 1 to 1000")
    if not p and not where and n < 10:
        p.append("a rule with no conditions needs min_count of at least 10")
    return p


def _cond_sql(c: dict) -> tuple[str, list]:
    f, op, v = c["field"], c["op"], c["value"]
    if op == "eq":
        return f"{f} = ?", [v]
    if op == "ne":
        return f"{f} != ?", [v]
    if op == "contains":
        return f"instr(lower({f}), lower(?)) > 0", [v]
    marks = ",".join("?" * len(v))
    return f"{f} {'IN' if op == 'in' else 'NOT IN'} ({marks})", list(v)


def compile_sql(rule: dict) -> tuple[str, list]:
    parts, params = ["source = ?"], [rule["source"]]
    for c in rule["where"]:
        s, p = _cond_sql(c)
        parts.append(s)
        params += p
    g, w = rule["group_by"], rule["window_s"]
    d = rule.get("distinct_field") or g
    sql = (f"SELECT {g} AS entity, ts / {w} AS bucket, COUNT(*) AS n, COUNT(DISTINCT {d}) AS d, GROUP_CONCAT(rowid) AS ids "
           f"FROM events WHERE {' AND '.join(parts)} GROUP BY entity, bucket "
           f"HAVING n >= {rule['min_count']} AND d >= {rule.get('min_distinct', 1)}")
    return sql, params


def _lit(v) -> str:
    return "'" + str(v).replace("'", "''") + "'" if isinstance(v, str) else str(v)


def render_sql(rule: dict) -> str:
    sql, params = compile_sql(rule)
    for p in params:
        sql = sql.replace("?", _lit(p), 1)
    return sql.replace(" FROM", "\nFROM").replace(" GROUP BY", "\nGROUP BY").replace(" HAVING", "\nHAVING")


def render_spl(rule: dict) -> str:
    q = [f"index={rule['source']}"]
    for c in rule["where"]:
        f, op, v = c["field"], c["op"], c["value"]
        if op == "eq":
            q.append(f'{f}={_lit(v).replace(chr(39), chr(34))}')
        elif op == "ne":
            q.append(f'{f}!="{v}"')
        elif op == "contains":
            q.append(f'{f}="*{v}*"')
        else:
            vals = " OR ".join(f'{f}="{x}"' for x in v)
            q.append(f"({vals})" if op == "in" else f"NOT ({vals})")
    g, w = rule["group_by"], rule["window_s"]
    d = rule.get("distinct_field")
    stats = f"count, dc({d}) as dc" if d else "count"
    cond = f"count>={rule['min_count']}" + (f" AND dc>={rule['min_distinct']}" if d and rule.get("min_distinct", 1) > 1 else "")
    return f"{' '.join(q)}\n| bin _time span={w}s\n| stats {stats} by _time, {g}\n| where {cond}"


def render_kql(rule: dict) -> str:
    table = {"edr": "EdrEvents", "idp": "SigninEvents", "cloud": "CloudAuditEvents"}[rule["source"]]
    conds = []
    for c in rule["where"]:
        f, op, v = c["field"], c["op"], c["value"]
        if op == "eq":
            conds.append(f'{f} == "{v}"' if isinstance(v, str) else f"{f} == {v}")
        elif op == "ne":
            conds.append(f'{f} != "{v}"')
        elif op == "contains":
            conds.append(f'{f} contains "{v}"')
        else:
            conds.append(f'{f} {"in" if op == "in" else "!in"} ({", ".join(chr(34) + str(x) + chr(34) for x in v)})')
    g, w = rule["group_by"], rule["window_s"]
    d = rule.get("distinct_field")
    s = "| summarize n=count()" + (f", d=dcount({d})" if d else "") + f" by bin(ts, {w}s), {g}"
    cond = f"n >= {rule['min_count']}" + (f" and d >= {rule['min_distinct']}" if d and rule.get("min_distinct", 1) > 1 else "")
    where = f"\n| where {' and '.join(conds)}" if conds else ""
    return f"{table}{where}\n{s}\n| where {cond}"


def load(events: list[dict]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    cols = ["ts", "source", "user", "host", "src_ip", "net", "action", "outcome", "process", "cmdline", "parent", "target", "self_target",
            "_incident", "_decoy"]
    db.execute(f"CREATE TABLE events ({', '.join(cols)})")
    db.executemany(f"INSERT INTO events VALUES ({','.join('?' * len(cols))})",
                   [tuple({**e, "self_target": "yes" if e.get("target") and e["target"] == e["user"] else "no"}[c] for c in cols) for e in events])
    return db


def backtest(db: sqlite3.Connection, rule: dict, technique: str) -> dict:
    sql, params = compile_sql(rule)
    alerts = []
    for entity, _bucket, n, d, ids in db.execute(sql, params).fetchall():
        rows = db.execute(f"SELECT _incident, _decoy, user, host, src_ip, parent, ts FROM events WHERE rowid IN ({ids})").fetchall()
        att = sum(1 for r in rows if r[0] and r[0].startswith(technique + "#"))
        other = sum(1 for r in rows if r[0] and not r[0].startswith(technique + "#"))
        dec = sum(1 for r in rows if r[1])
        half = len(rows) / 2
        kind = "attack" if att >= half else "other-attack" if other >= half else "decoy" if dec >= half else "noise"
        incs = sorted({r[0] for r in rows if r[0] and r[0].startswith(technique + "#")})
        alerts.append({"entity": entity, "ts": min(r[6] for r in rows), "events": n, "distinct": d, "kind": kind, "incidents": incs,
                       "users": sorted({r[2] for r in rows})[:3], "ids": [int(i) for i in ids.split(",")]})
    alerts.sort(key=lambda a: a["ts"])
    total = db.execute("SELECT COUNT(DISTINCT _incident) FROM events WHERE _incident LIKE ?", (technique + "#%",)).fetchone()[0]
    scored = [a for a in alerts if a["kind"] != "other-attack"]
    hit = {i for a in alerts if a["kind"] == "attack" for i in a["incidents"]}
    prec = sum(1 for a in scored if a["kind"] == "attack") / len(scored) if scored else 0.0
    rec = len(hit) / total if total else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"alerts": alerts, "alert_count": len(alerts), "attack_alerts": sum(a["kind"] == "attack" for a in alerts),
            "decoy_alerts": sum(a["kind"] == "decoy" for a in alerts), "noise_alerts": sum(a["kind"] == "noise" for a in alerts),
            "incidents_total": total, "incidents_hit": len(hit), "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3)}


def _values(db: sqlite3.Connection, field: str, ids: list[int]) -> set:
    if not ids:
        return set()
    return {r[0] for r in db.execute(f"SELECT {field} FROM events WHERE rowid IN ({','.join(map(str, ids))})")}


def tune(train_db: sqlite3.Connection, rule: dict, technique: str, max_edits: int = 4) -> dict:
    cur, best, edits = rule, backtest(train_db, rule, technique), []
    for _ in range(max_edits):
        fp_ids = [i for a in best["alerts"] if a["kind"] in ("decoy", "noise") for i in a["ids"]]
        att_ids = [i for a in best["alerts"] if a["kind"] == "attack" for i in a["ids"]]
        cands: list[tuple[str, dict]] = []
        for f in ("parent", "net", "self_target"):
            if not fp_ids or any(c["field"] == f for c in cur["where"]):
                continue
            only_fp = sorted(_values(train_db, f, fp_ids) - _values(train_db, f, att_ids) - {""})
            if only_fp:
                c = {"field": f, "op": "ne", "value": only_fp[0]} if len(only_fp) == 1 else {"field": f, "op": "not_in", "value": only_fp}
                cands.append((f"exclude {f} {only_fp}", {**cur, "where": cur["where"] + [c]}))
        if cur["source"] == "idp" or cur.get("distinct_field"):
            for n in (5, 10, 15, 20):
                if n > cur.get("min_distinct", 1):
                    cands.append((f"require {n} distinct users", {**cur, "distinct_field": "user", "min_distinct": n}))
        for n in (cur["min_count"] * 2, cur["min_count"] * 4):
            cands.append((f"raise min_count to {n}", {**cur, "min_count": n}))
        pick = None
        for label, cand in cands:
            if validate(cand):
                continue
            r = backtest(train_db, cand, technique)
            if r["f1"] > best["f1"] and r["recall"] >= best["recall"] and (pick is None or r["f1"] > pick[2]["f1"]):
                pick = (label, cand, r)
        if not pick:
            break
        edits.append(pick[0])
        cur, best = pick[1], pick[2]
    return {"rule": cur, "edits": edits, "train": best}


def attack_info(tid: str) -> dict | None:
    t = TECHNIQUES.get(tid)
    return {"id": tid, **t} if t else None
