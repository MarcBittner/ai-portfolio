"""Code decides: a query is safe, grounded in the intel, and accurate on replay, or it cannot alert."""

import re
import sqlite3
import threading

from huntverify import hunts, telemetry

TRAIN_SEED, HOLDOUT_SEED = 11, 29
MIN_PRECISION, MIN_RECALL, MAX_ROWS = 0.8, 0.8, 500
FUNCTIONS = {"like", "glob", "lower", "upper", "instr", "substr", "length", "count", "sum", "max", "min", "coalesce", "trim", "replace"}
_lock = threading.Lock()


def _authorize(action, arg1, arg2, _db, _trigger):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 in telemetry.SOURCES:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2 and arg2.lower() in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run(sql: str, seed: int, missing: str = "") -> tuple[list[dict], str]:
    db, _ = telemetry.database(seed, missing)
    steps = [0]

    def budget() -> int:
        steps[0] += 1
        return steps[0] > 2000

    with _lock:
        db.set_authorizer(_authorize)
        db.set_progress_handler(budget, 1000)
        try:
            cur = db.execute(sql.strip().rstrip(";"))
            names = [d[0] for d in cur.description or []]
            if "event_id" not in names:
                return [], "the query must return event_id"
            rows = [dict(zip(names, r, strict=True)) for r in cur.fetchmany(MAX_ROWS + 1)]
        except (sqlite3.Error, sqlite3.Warning) as exc:
            return [], str(exc)
        finally:
            db.set_authorizer(None)
            db.set_progress_handler(None, 0)
    return (rows[:MAX_ROWS], "") if len(rows) <= MAX_ROWS else ([], f"more than {MAX_ROWS} rows: too broad to alert on")


def ungrounded(sql: str, intel: str) -> list[str]:
    """String literals (split on wildcards) that the intel note never mentions."""
    code = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S)
    literals = [m.group(1) or m.group(2) or "" for m in re.finditer(r"'((?:[^']|'')*)'|\"([^\"]*)\"", code)]
    low = intel.lower()
    return sorted({part for lit in literals for part in re.split(r"[%*_?]+", lit) if len(part.strip("/. ")) > 1 and part.lower() not in low})


def score(rows: list[dict], truth: set[str]) -> dict:
    got = {str(r["event_id"]) for r in rows}
    tp = len(got & truth)
    return {"matched": len(got), "true_positives": tp, "false_positives": len(got) - tp, "missed": len(truth) - tp,
            "precision": round(tp / len(got), 2) if got else 0.0, "recall": round(tp / len(truth), 2) if truth else 0.0}


def verify(hunt_id: str, sql: str) -> dict:
    hunt = hunts.HUNTS[hunt_id]
    rows, err = run(sql, TRAIN_SEED)
    checks = [{"id": "safe", "label": "Read-only, telemetry tables only, bounded", "ok": not err, "detail": err or "ran under a deny-by-default SQLite authorizer"}]
    invented = ungrounded(sql, hunt["intel"])
    checks.append({"id": "grounded", "label": "Every indicator and path appears in the intel", "ok": not invented,
                   "detail": "not in the intel: " + ", ".join(invented) if invented else "all string literals trace to the note"})
    result: dict = {"hunt": hunt_id, "sql": sql, "checks": checks, "rows": [], "replay": None, "holdout": None}
    if not err:
        _, truth = telemetry.database(TRAIN_SEED)
        replay = score(rows, truth[hunt_id])
        held_rows, held_err = run(sql, HOLDOUT_SEED)
        held = score(held_rows, telemetry.database(HOLDOUT_SEED)[1][hunt_id])
        for key, floor in (("precision", MIN_PRECISION), ("recall", MIN_RECALL)):
            ok = not held_err and min(replay[key], held[key]) >= floor
            checks.append({"id": key, "label": f"{key.title()} at least {floor} on both days", "ok": ok, "detail": f"replay {replay[key]}, unseen day {held[key]}"})
        result.update(replay=replay, holdout=held, rows=[{**r, "label": "attack" if str(r["event_id"]) in truth[hunt_id] else "benign"} for r in rows[:25]])
    result["passed"] = all(c["ok"] for c in checks)
    return result


def timeline(host: str, around: str, window: int = 30) -> list[dict]:
    def minute(t: str) -> int:
        return int(t[:2]) * 60 + int(t[3:])

    rows, _ = telemetry.generate(TRAIN_SEED)
    out = [{"ts": r["ts"], "source": telemetry.SOURCES[t][0], "event_id": r["event_id"],
            "what": r.get("cmdline") or r.get("program") or (f"{r['dest_domain']} {r['dest_ip']} {r['bytes_out']} bytes" if t == "network_events" else r.get("path", ""))}
           for t, rs in rows.items() for r in rs if r["host"] == host and abs(minute(r["ts"]) - minute(around)) <= window]
    return sorted(out, key=lambda e: (e["ts"], e["event_id"]))


def coverage(missing: str = "") -> list[dict]:
    out = []
    for hid, h in hunts.HUNTS.items():
        rows, _ = run(h["sql"], TRAIN_SEED, missing)
        out.append({"hunt": hid, "title": h["title"], "technique": h["technique"], "source": telemetry.SOURCES[h["table"]][0],
                    "recall": score(rows, telemetry.database(TRAIN_SEED)[1][hid])["recall"]})
    return out


def evaluate(seeds: tuple[int, ...] = (101, 202, 303)) -> dict:
    per_hunt = []
    for hid, h in hunts.HUNTS.items():
        scores = [score(run(h["sql"], s)[0], telemetry.database(s)[1][hid]) for s in seeds]
        per_hunt.append({"hunt": h["title"], "precision": min(s["precision"] for s in scores), "recall": min(s["recall"] for s in scores)})
    refusals = []
    for name, hid, sql, expect in hunts.BAD:
        failed = [c["id"] for c in verify(hid, sql)["checks"] if not c["ok"]]
        refusals.append({"case": name, "expected": expect, "failed": failed, "ok": expect in failed})
    gate = all(p["precision"] >= MIN_PRECISION and p["recall"] >= MIN_RECALL for p in per_hunt) and all(r["ok"] for r in refusals)
    return {"seeds": list(seeds), "reference_hunts_worst_case": per_hunt, "bad_queries": refusals, "gate": "pass" if gate else "FAIL"}


if __name__ == "__main__":
    import json

    report = evaluate()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["gate"] == "pass" else 1)
