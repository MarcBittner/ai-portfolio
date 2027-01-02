"""40 practice copies with the right answer written down first: 30 with one planted fault, 10 clean.

    python -m paymove.count --seed 11            print the count
    python -m paymove.count --seed N --write     record it for the page

A case is built from the seed alone; its expected answer is fixed before the check runs.
"""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import tempfile
from pathlib import Path

from . import data
from .check import CHECKS, Env
from .sqlrun import connect

RECORDED = Path(__file__).resolve().parent / "count.json"
PER_FAULT, PER_CLEAN = 3, 2
CONNECTION_FAULTS = ("old_outside", "old_inside", "direct", "refused", "twice")
LABELS = {
    "old_outside": "Old address left in the gateway for partners outside",
    "old_inside": "Old address left in the gateway for systems inside",
    "direct": "Address of one new server instead of the shared one",
    "refused": "A partner that refuses the new servers' addresses",
    "twice": "The same message delivered twice",
    "short_table": "A table short by a few rows",
    "changed_content": "Same number of rows, changed content",
    "runs_twice": "A job set to run on both sides",
    "runs_never": "A job no side runs",
    "server_gone": "A job tied to a server that is gone",
    "rows_added": "Clean: rows added since the copy",
    "work_table": "Clean: a batch job's work table is empty in the copy",
    "ended": "Clean: a job that ended during the copy",
    "slow": "Clean: a slow answer inside the limit",
    "same_file": "Clean: the same file name on both sides",
}
PAY_NAMES = [name for name, _, _ in data.WAITING_JOBS]


def _sql(side: str, *statements):
    def change(old, new):
        db = connect({"old": old, "new": new}[side])
        for sql, values in statements:
            db.execute(sql, values)
        db.close()

    return change


def _waiting(job):
    return f"PRCSNAME = '{job}' AND RUNDTTM >= '2027-01-01'"


def case(kind: str, rng: random.Random) -> tuple[str, dict, dict]:
    """(visitor's choice, arguments of the run, what the check must say)"""
    node, name, _, _ = rng.choice(data.PARTNERS)
    job = rng.choice(PAY_NAMES)
    table = rng.choice([t for t in data.PEOPLE_TABLES if t != "PS_NAMES"])
    gateway_sql = "UPDATE PSGATEWAY SET CONNURL = ? WHERE CONNGATEWAYID = ?"
    if kind == "old_outside":
        return "A", {}, {"check": "connections", "result": "old_server", "nodes": ["BW_BANK"]}
    if kind == "old_inside":
        inside = [n for n, _, g, _ in data.PARTNERS if g == data.INSIDE_GATEWAY]
        change = _sql("new", (gateway_sql, (data.gateway_url(data.OLD_HOST), data.INSIDE_GATEWAY)))
        return "C", {"change": change}, {"check": "connections", "result": "old_server", "nodes": sorted(inside)}
    if kind == "direct":
        server = rng.choice([1, 2])
        gateway = rng.choice([data.OUTSIDE_GATEWAY, data.INSIDE_GATEWAY])
        url = data.gateway_url([data.NEW1_HOST, data.NEW2_HOST][server - 1])
        return "C", {"change": _sql("new", (gateway_sql, (url, gateway)))}, {
            "check": "connections", "open_server": f"new{server}",
            "nodes": sorted(n for n, _, g, _ in data.PARTNERS if g == gateway)}
    if kind == "refused":
        return "C", {"settings": {"refuses_new": [node]}}, {"check": "connections", "result": "refused", "nodes": [node]}
    if kind == "twice":
        def route(db):
            db.execute("INSERT INTO PSIBRTNGDEFN VALUES (?, 'PSFT_HR', ?, 'A')", (f"HR_TO_{node[3:]}_TEST", node))

        return "C", {"before_copy": route}, {"check": "connections", "result": "twice", "nodes": [node]}
    if kind == "short_table":
        rows = rng.randint(2, 6)
        delete = f"DELETE FROM {table} WHERE rowid IN (SELECT rowid FROM {table} ORDER BY rowid LIMIT ? OFFSET ?)"
        return "C", {"change": _sql("new", (delete, (rows, rng.randrange(100))))}, {
            "check": "records", "table": table, "short": True}
    if kind == "changed_content":
        if rng.random() < 0.5:
            person = f"BW{rng.randrange(0, 1600, 7):05d}"
            cut = "UPDATE PS_NAMES SET LAST_NAME = substr(LAST_NAME, 1, length(LAST_NAME) - 1) WHERE EMPLID = ?"
            return "C", {"change": _sql("new", (cut, (person,)))}, {"check": "records", "table": "PS_NAMES", "short": False}
        cent = f"UPDATE {table} SET AMOUNT = AMOUNT + 1 WHERE rowid = ?"
        return "C", {"change": _sql("new", (cent, (rng.randrange(1, 500),)))}, {
            "check": "records", "table": table, "short": False}
    if kind in ("runs_twice", "runs_never"):
        side, status = ("new", "5") if kind == "runs_twice" else ("old", "4")
        change = _sql(side, (f"UPDATE PSPRCSRQST SET RUNSTATUS = ? WHERE {_waiting(job)}", (status,)))
        return "C", {"change": change}, {"check": "jobs", "job": job, "problem": kind}
    if kind == "server_gone":
        def gone(db):
            db.execute(f"UPDATE PSPRCSRQST SET SERVERNAMERQST = 'PSNT' WHERE {_waiting(job)}")

        return "C", {"before_copy": gone}, {"check": "jobs", "job": job, "problem": kind}
    clean = {"clean": True}
    if kind == "rows_added":
        return "C", {"added": rng.randint(300, 900)}, clean
    if kind == "work_table":
        insert = f"INSERT INTO {data.WORK_TABLE} VALUES (?, '2027-01-09', ?, ?)"
        rows = [(insert, (f"BW{i:05d}", i, rng.randint(1, 9000))) for i in range(rng.randint(20, 60))]
        return "C", {"change": _sql("old", *rows)}, clean
    if kind == "ended":
        def running(db):
            db.execute(f"UPDATE PSPRCSRQST SET RUNSTATUS = '7' WHERE {_waiting(job)}")

        ended = _sql("old", (f"UPDATE PSPRCSRQST SET RUNSTATUS = '9' WHERE {_waiting(job)}", ()))
        return "C", {"before_copy": running, "change": ended}, clean
    if kind == "slow":
        return "C", {"settings": {"delay": {node: rng.choice([0.2, 0.3])}}}, clean
    if kind == "same_file":
        def same(db):
            db.execute(f"UPDATE PSPRCSRQST SET OUTDEST = '/psft/interfaces/payfile.txt' WHERE {_waiting(job)}")

        return "C", {"before_copy": same}, clean
    raise ValueError(kind)


def kinds() -> list[str]:
    faults = [k for k, label in LABELS.items() if not label.startswith("Clean")]
    clean = [k for k, label in LABELS.items() if label.startswith("Clean")]
    return faults * PER_FAULT + clean * PER_CLEAN


def judge(result: dict, expected: dict) -> str:
    """right, wrong_reason or missed for a planted fault; passed or stopped for a clean copy."""
    if expected.get("clean"):
        return "passed" if result["verdict"] == "GO" else "stopped"
    if result["verdict"] == "GO":
        return "missed"
    checks = result["checks"]
    target = expected["check"]
    if any(checks[name]["status"] != "good" for name in CHECKS if name != target):
        return "wrong_reason"
    check = checks[target]
    if target == "records":
        bad = [t for t in check.get("list", []) if not t["same"]]
        ok = [t["table"] for t in bad] == [expected["table"]]
        ok = ok and (bad[0]["found"] < bad[0]["listed"]) == expected["short"]
    elif target == "jobs":
        flagged = {(j["job"], j["problem"]) for j in check.get("list", []) if j["problem"]}
        ok = flagged == {(expected["job"], expected["problem"])}
    elif "open_server" in expected:
        lost = {(m["node"], m["stopped"]) for m in check.get("messages", []) if m["result"] != "ok"}
        ok = check["status"] == "open" and lost == {(n, expected["open_server"]) for n in expected["nodes"]}
    else:
        first = [m for m in check.get("messages", []) if m["stopped"] is None and m["result"] != "ok"]
        ok = sorted(m["node"] for m in first) == expected["nodes"] and {m["result"] for m in first} == {expected["result"]}
    return "right" if ok else "wrong_reason"


def run(seed: int, env: Env) -> dict:
    cases = []
    for number, kind in enumerate(kinds(), 1):
        choice, arguments, expected = case(kind, random.Random(f"{seed}-{number}"))
        result = env.run(choice, **arguments)
        cases.append({
            "number": number, "kind": kind, "label": LABELS[kind], "expected": expected,
            "verdict": result["headline"], "reason": result["reason"], "outcome": judge(result, expected),
            "ping_said_success": result["ping_said_success"],
        })
    return summary(seed, cases)


def summary(seed: int, cases: list[dict]) -> dict:
    faults = [c for c in cases if not c["expected"].get("clean")]
    connection = [c for c in faults if c["kind"] in CONNECTION_FAULTS]
    return {
        "seed": seed,
        "copies": len(cases),
        "faults": len(faults),
        "right": sum(c["outcome"] == "right" for c in faults),
        "wrong_reason": sum(c["outcome"] == "wrong_reason" for c in faults),
        "missed": sum(c["outcome"] == "missed" for c in faults),
        "clean": len(cases) - len(faults),
        "clean_stopped": sum(c["outcome"] == "stopped" for c in cases),
        "connection_faults": len(connection),
        "ping_alone_success": sum(c["ping_said_success"] for c in connection),
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        env = Env(Path(folder) / "env", seed=args.seed)
        try:
            counted = run(args.seed, env)
        finally:
            env.close()
    for c in counted["cases"]:
        if c["outcome"] not in ("right", "passed"):
            print(c["number"], c["kind"], c["outcome"], c["verdict"], c["reason"])
    print(json.dumps({k: v for k, v in counted.items() if k != "cases"}))
    if args.write:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                cwd=RECORDED.parent, check=True).stdout.strip()
        RECORDED.write_text(json.dumps(counted | {"rules_commit": commit}, indent=1) + "\n")


if __name__ == "__main__":
    main()
