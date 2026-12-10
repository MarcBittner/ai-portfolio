"""The daily run: every check on every environment, then one hash-chained, machine-readable record per check."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, timedelta

from .alerts import alert_test
from .estate import BY_KEY, ENVIRONMENTS
from .restore import restore_test, take_backup

CHECKS = {
    "restore": {"title": "Backup restores and matches", "controls": ["cp-9", "cp-9.1", "cp-10"]},
    "alert": {"title": "Test alert reaches on-call", "controls": ["si-4", "si-4.5", "ir-4"]},
}
FAULTS = {
    "short_dump": ("restore", "Backup is missing rows"),
    "corrupt_file": ("restore", "Backup file is cut off"),
    "stale_backup": ("restore", "No recent backup"),
    "slow_restore": ("restore", "Restore too slow"),
    "threshold_drift": ("alert", "Alert threshold raised"),
    "dead_route": ("alert", "Alert goes to a retired rotation"),
    "silence_left_on": ("alert", "Silence left in place"),
    "collector_down": ("both", "Check never reported"),
}
RUNBOOK = {
    "short_dump": "Compare per-table row counts against the manifest at backup time and fail the backup job on any shortfall.",
    "corrupt_file": "Verify the backup object's checksum after upload; keep the previous good copy until the new one restores.",
    "stale_backup": "Page when the newest backup is older than the recovery point objective, not only when the backup job errors.",
    "slow_restore": "Raise restore throughput (parallel restore, warm standby) or agree a longer recovery time with the client in writing.",
    "threshold_drift": "Keep alert thresholds in version control and block a change that stops the test signal from firing.",
    "dead_route": "Validate every alert route against the live on-call schedule in the same pipeline that deploys the rules.",
    "silence_left_on": "Require an expiry on every silence and report any silence older than the change it covered.",
    "collector_down": "Treat a missing result as unproven and page the capability owner if a check has not reported by the daily cutoff.",
}
SAMPLES = {
    "bad_day": {"label": "A bad morning", "faults": {"casework": ["short_dump"], "grants": ["dead_route"], "records": ["collector_down"]}},
    "silent_drift": {"label": "Everything looks green", "faults": {"benefits": ["threshold_drift"], "casework": ["stale_backup"], "grants": ["slow_restore"]}},
    "healthy": {"label": "A healthy day", "faults": {}},
}
GENESIS = "0" * 64


class BadInput(ValueError):
    pass


def _numbers(value):
    # A browser sends 5.0 back as 5, which must not read as an edit.
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {k: _numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_numbers(v) for v in value]
    return value


def _canonical(record: dict) -> bytes:
    return json.dumps(_numbers(record), sort_keys=True, separators=(",", ":")).encode()


def _hash(record: dict) -> str:
    return hashlib.sha256(_canonical({k: v for k, v in record.items() if k != "hash"})).hexdigest()


def clean_faults(faults: dict) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for env, names in faults.items():
        if env not in BY_KEY or not isinstance(names, list) or any(n not in FAULTS for n in names):
            raise BadInput("unknown environment or fault")
        out[env] = set(names)
    return out


def run_day(day: str, faults: dict) -> dict:
    try:
        date.fromisoformat(day)
    except ValueError as err:
        raise BadInput("day must be YYYY-MM-DD") from err
    injected = clean_faults(faults)
    records, previous = [], GENESIS
    for env in ENVIRONMENTS:
        here = injected.get(env.key, set())
        for kind, meta in CHECKS.items():
            if "collector_down" in here:
                result = {"observed": None, "required": None, "problems": ["no result was reported for this check today"]}
                status = "unproven"
            else:
                result = restore_test(env, take_backup(env, day, here), here) if kind == "restore" else alert_test(env, here)
                status = "fail" if result["problems"] else "pass"
            causes = sorted(f for f in here if FAULTS[f][0] in (kind, "both")) if status != "pass" else []
            record = {"record": len(records) + 1, "day": day, "environment": env.key, "check": kind, "controls": meta["controls"],
                      "status": status, **result, "runbook_steps": [RUNBOOK[c] for c in causes], "previous": previous}
            record["hash"] = previous = _hash(record)
            records.append(record)
    posture = []
    for env in ENVIRONMENTS:
        mine = [r for r in records if r["environment"] == env.key]
        statuses = {r["status"] for r in mine}
        state = "not met" if "fail" in statuses else "unproven" if "unproven" in statuses else "proven"
        posture.append({"environment": env.key, "name": env.name, "about": env.about, "cloud": env.cloud, "targets": env.targets,
                        "overrides": sorted(env.overrides), "state": state})
    summary = {s: sum(r["status"] == s for r in records) for s in ("pass", "fail", "unproven")}
    return {"day": day, "summary": summary, "posture": posture, "records": records, "head": previous}


def verify(records: list[dict]) -> dict:
    previous = GENESIS
    for i, record in enumerate(records, start=1):
        if record.get("previous") != previous or record.get("hash") != _hash(record):
            return {"intact": False, "broken_at": i, "checked": i}
        previous = record["hash"]
    return {"intact": bool(records), "broken_at": None, "checked": len(records)}


def _uuid(text: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, text))


def oscal(report: dict) -> dict:
    """OSCAL assessment-results layout. Not validated against the official schema."""
    observations, findings = [], []
    for r in report["records"]:
        oid = _uuid(r["hash"])
        observations.append({
            "uuid": oid, "title": f"{CHECKS[r['check']]['title']}: {r['environment']}", "methods": ["TEST"],
            "collected": f"{r['day']}T06:00:00Z",
            "description": "; ".join(r["problems"]) or "met the standard",
            "props": [{"name": "status", "value": r["status"]}, {"name": "evidence-sha256", "value": r["hash"]}],
        })
        for control in r["controls"]:
            findings.append({
                "uuid": _uuid(r["hash"] + control), "title": f"{control} {r['environment']}",
                "description": CHECKS[r["check"]]["title"],
                "target": {"type": "objective-id", "target-id": control,
                           "status": {"state": "satisfied" if r["status"] == "pass" else "not-satisfied",
                                      "reason": {"pass": "pass", "fail": "fail", "unproven": "other"}[r["status"]]}},
                "related-observations": [{"observation-uuid": oid}],
            })
    controls = sorted({c for r in report["records"] for c in r["controls"]})
    return {"assessment-results": {
        "uuid": _uuid(report["head"]),
        "metadata": {"title": f"Daily recovery and alerting evidence {report['day']}", "last-modified": f"{report['day']}T06:00:00Z",
                     "version": "1", "oscal-version": "1.1.2"},
        "import-ap": {"href": "#daily-job"},
        "results": [{"uuid": _uuid("result" + report["head"]), "title": report["day"], "description": "automated daily run",
                     "start": f"{report['day']}T06:00:00Z",
                     "reviewed-controls": {"control-selections": [{"include-controls": [{"control-id": c} for c in controls]}]},
                     "observations": observations, "findings": findings}],
    }}


def history(today: str, faults: dict, days: int = 14) -> list[dict]:
    """Earlier days are scripted: three known incidents, otherwise healthy."""
    scripted = {11: {"grants": ["slow_restore"]}, 7: {"benefits": ["silence_left_on"]}, 3: {"records": ["corrupt_file"]}}
    end = date.fromisoformat(today)
    out = []
    for back in range(days - 1, -1, -1):
        day = (end - timedelta(days=back)).isoformat()
        report = run_day(day, faults if back == 0 else scripted.get(back, {}))
        out.append({"day": day, "states": {p["environment"]: p["state"] for p in report["posture"]}})
    return out


def evaluate() -> dict:
    """Every fault on every environment, plus clean days: the expected check must catch it and no other check may flag."""
    rows = []
    for fault, (kind, label) in [*FAULTS.items(), (None, ("none", "Clean day (no fault)"))]:
        hits = total = 0
        for env in ENVIRONMENTS:
            for day in ("2026-01-05", "2026-02-17", "2026-03-29"):
                report = run_day(day, {env.key: [fault]} if fault else {})
                flagged = {(r["environment"], r["check"]) for r in report["records"] if r["status"] != "pass"}
                expected = set() if not fault else {(env.key, k) for k in CHECKS if kind in (k, "both")}
                hits += flagged == expected
                total += 1
        rows.append({"case": label, "caught": hits, "runs": total})
    return {"rows": rows, "passed": all(r["caught"] == r["runs"] for r in rows)}


if __name__ == "__main__":
    import sys

    result = evaluate()
    for row in result["rows"]:
        print(f"{row['caught']:>3}/{row['runs']:<3} {row['case']}")
    sys.exit(0 if result["passed"] else 1)
