"""Labelled checks with a baseline gate: python -m patchguard.evaluate [--write-baseline]"""

import json
import sys
from pathlib import Path

from patchguard import drift, fleet, osq, triage

BASELINE = Path(__file__).parent / "baseline.json"
FLEET = fleet.build_fleet()
CLUSTERS = {c["id"]: c for c in triage.clusters(FLEET)}

LINT_CASES = [
    ("SELECT host, build FROM os_version WHERE build < '26100.3194'", 3600, "ok"),
    ("SELECT * FROM os_version", 3600, "select-star"),
    ("SELECT host FROM bitlocker_info WHERE protection_status = 0", 300, "ok"),
    ("SELECT host, name FROM programs", 3600, "unbounded-table"),
    ("SELECT path FROM file WHERE path LIKE 'C:\\%'", 3600, "expensive-table"),
    ("SELECT host FROM registry WHERE key LIKE 'HKEY%'", 3600, "expensive-table"),
    ("SELECT host FROM mystery_table", 3600, "unknown-table"),
    ("DELETE FROM patches", 3600, "not-read-only"),
    ("SELECT host FROM uptime; DROP TABLE hosts", 3600, "not-read-only"),
    ("SELECT host FROM uptime WHERE days > 14", 10, "interval-too-short"),
    ("SELECT host, version FROM programs WHERE name = 'Google Chrome'", 300, "interval-too-short"),
    ("SELECT a.host FROM hosts a JOIN uptime b ON a.host=b.host JOIN os_version c ON a.host=c.host JOIN patches d ON a.host=d.host WHERE d.hotfix_id='x'", 3600, "too-many-joins"),
    ("SELECT count(*) FROM hosts WHERE ring = 2", 600, "ok"),
    ("", 3600, "empty"),
]

NL_CASES = [
    ("Which devices are behind the target build?", lambda d: not fleet.at_target(d)),
    ("Which machines have BitLocker off?", lambda d: not d.bitlocker_on),
    ("Show hosts with low free disk space", lambda d: d.free_gb < 10),
    ("Who has been running without a reboot?", lambda d: d.uptime_days > 14),
    ("Which devices have an outdated Chrome?", lambda d: fleet.build_key(d.chrome) < fleet.build_key(fleet.CHROME_TARGET)),
    ("Which agents are silent or not reporting?", lambda d: d.agent_seen_hours > fleet.STALE_HOURS),
    ("Who installed KB5051987?", fleet.at_target),
]

DRAFT_CASES = [
    ("0x800f0922", "6 devices hit 0x800f0922 on a full system partition. Clear caches in batches of 1, at most 2 retries.\nACTION: free-disk", True),
    ("0x800f0922", "WS-0025 and WS-0026 failed with 0x800f0922; retry in batches of 1.\nACTION: free-disk", True),
    ("0x800f0922", "WS-0001 failed with 0x800f0922.\nACTION: free-disk", False),
    ("0x800f0922", "6 devices failed with 0x80070643.\nACTION: free-disk", False),
    ("0x800f0922", "6 devices failed; reimage them all.\nACTION: reimage-device", False),
    ("0x800f0922", "6 devices failed and 40 more are at risk.\nACTION: free-disk", False),
    ("0x800f0922", "6 devices failed. No action line.", False),
]

DRIFT_CASES = [
    ("WS-0003", "healthy"), ("WS-0011", "failed-update"), ("WS-0025", "failed-update"), ("WS-0042", "reboot-stuck"),
    ("WS-0048", "unverified"), ("WS-0021", "unverified"), ("WS-0056", "security-drift"), ("WS-0065", "not-yet-due"),
]


def _lint() -> dict:
    ok = 0
    for sql, interval, expect in LINT_CASES:
        rules = {p["rule"] for p in osq.lint(sql, interval)}
        ok += (not rules) if expect == "ok" else (expect in rules)
    return {"name": "query linter", "passed": ok, "total": len(LINT_CASES)}


def _nl() -> dict:
    db = fleet.to_sqlite(FLEET)
    ok = 0
    for q, pred in NL_CASES:
        sql = osq.question_to_sql(q, "offline")["sql"]
        if not sql or osq.lint(sql):
            continue
        got = {r[0] for r in db.execute(sql)}
        ok += got == {d.id for d in FLEET if pred(d)}
    return {"name": "question to hosts", "passed": ok, "total": len(NL_CASES)}


def _draft() -> dict:
    ok = sum((not triage.guard(text, CLUSTERS[code])) == expect for code, text, expect in DRAFT_CASES)
    return {"name": "update guard", "passed": ok, "total": len(DRAFT_CASES)}


def _drift() -> dict:
    by = {d.id: d for d in FLEET}
    ok = sum(drift.classify(by[i], by[i].ring < 3) == c for i, c in DRIFT_CASES)
    return {"name": "reported vs actual", "passed": ok, "total": len(DRIFT_CASES)}


def run() -> dict:
    suites = [_lint(), _nl(), _draft(), _drift()]
    base = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    for s in suites:
        s["baseline"] = base.get(s["name"], s["total"])
        s["gate"] = "pass" if s["passed"] >= s["baseline"] else "blocked"
    return {"suites": suites, "gate": "pass" if all(s["gate"] == "pass" for s in suites) else "blocked"}


if __name__ == "__main__":
    res = run()
    if "--write-baseline" in sys.argv:
        BASELINE.write_text(json.dumps({s["name"]: s["passed"] for s in res["suites"]}, indent=1) + "\n")
    for s in res["suites"]:
        print(f"{s['name']:22} {s['passed']}/{s['total']}  baseline {s['baseline']}  {s['gate']}")
    print("gate:", res["gate"])
    sys.exit(res["gate"] != "pass")
