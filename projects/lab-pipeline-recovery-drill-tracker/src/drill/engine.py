"""Drill scoring. Every number and verdict shown anywhere comes from this module."""

from __future__ import annotations

from datetime import date, datetime

TODAY = date(2026, 12, 1)
CADENCE_DAYS = 90

SERVICES = [
    {"id": "accession", "name": "Sample accessioning", "what": "Registers each blood tube and its chain of custody.",
     "rto": 60, "rpo": 5},
    {"id": "sequencer-ingest", "name": "Sequencer run ingest", "what": "Copies raw run output off the instruments.",
     "rto": 240, "rpo": 60},
    {"id": "analysis", "name": "Analysis pipeline", "what": "Turns raw reads into a scored result on the cluster.",
     "rto": 480, "rpo": 240},
    {"id": "report-release", "name": "Result report release", "what": "Sends signed results to the ordering clinician.",
     "rto": 120, "rpo": 15},
    {"id": "lims-db", "name": "Lab information database", "what": "The system of record every other step writes to.",
     "rto": 60, "rpo": 5},
]
SERVICE = {s["id"]: s for s in SERVICES}


def _drill(sid, did, day, scenario, backup, outage, healthy, expected, restored, checksum, operator, ticket):
    return {"id": did, "service": sid, "date": day, "scenario": scenario, "last_backup": backup, "outage": outage,
            "healthy": healthy, "records_expected": expected, "records_restored": restored, "checksum": checksum,
            "operator": operator, "ticket": ticket}


DRILLS = [
    _drill("accession", "DR-041", "2026-11-12", "Zone failure under the accessioning API",
           "2026-11-12 09:57", "2026-11-12 10:00", "2026-11-12 10:38", 1842, 1842, "match", "R. Okafor", "CHG-2291"),
    _drill("sequencer-ingest", "DR-042", "2026-11-18", "Object storage bucket unavailable mid-run",
           "2026-11-18 13:20", "2026-11-18 14:00", "2026-11-18 19:05", 96, 96, "match", "L. Brandt", "CHG-2310"),
    _drill("analysis", "DR-043", "2026-11-20", "Kubernetes cluster lost; rebuild from Terraform",
           "2026-11-20 06:00", "2026-11-20 08:00", "2026-11-20 13:10", 310, 310, "not run", "M. Santos", "CHG-2318"),
    _drill("report-release", "DR-033", "2026-07-29", "Release queue corrupted",
           "2026-07-29 15:52", "2026-07-29 16:00", "2026-07-29 17:15", 57, 57, "match", "R. Okafor", "CHG-1984"),
    _drill("lims-db", "DR-044", "2026-11-24", "Primary database deleted; point-in-time restore",
           "2026-11-24 01:58", "2026-11-24 02:00", "2026-11-24 02:49", 20418, 20416, "match", "L. Brandt", "CHG-2335"),
]
DRILL = {d["id"]: d for d in DRILLS}


def _minutes(a: str, b: str) -> int:
    fmt = "%Y-%m-%d %H:%M"
    return int((datetime.strptime(b, fmt) - datetime.strptime(a, fmt)).total_seconds() // 60)


def score(drill: dict) -> dict:
    svc = SERVICE[drill["service"]]
    rto = _minutes(drill["outage"], drill["healthy"])
    rpo = _minutes(drill["last_backup"], drill["outage"])
    lost = drill["records_expected"] - drill["records_restored"]
    age = (TODAY - date.fromisoformat(drill["date"])).days
    checks = [
        {"id": "rto", "name": "Recovery time objective", "ok": rto <= svc["rto"],
         "detail": f"outage to healthy took {rto} min; objective {svc['rto']} min",
         "fix": f"Cut {rto - svc['rto']} min from recovery: script the manual restore steps and keep standby capacity warm."},
        {"id": "rpo", "name": "Recovery point objective", "ok": rpo <= svc["rpo"],
         "detail": f"last backup was {rpo} min before the outage; objective {svc['rpo']} min",
         "fix": "Back up more often, or ship the write log continuously."},
        {"id": "records", "name": "Every record came back", "ok": lost == 0,
         "detail": f"{drill['records_restored']} of {drill['records_expected']} records restored",
         "fix": f"Find the {lost} missing records, open a deviation, and reconcile them by sample ID."},
        {"id": "checksum", "name": "Restored data verified", "ok": drill["checksum"] == "match",
         "detail": f"checksum comparison: {drill['checksum']}",
         "fix": "Make the checksum comparison a required pipeline step so a restore cannot finish without it."},
    ]
    failed = [c for c in checks if not c["ok"]]
    return {"rto_min": rto, "rpo_min": rpo, "records_lost": lost, "age_days": age, "overdue": age > CADENCE_DAYS,
            "checks": checks, "result": "failed" if failed else "passed", "actions": [c["fix"] for c in failed]}


def board() -> list[dict]:
    rows = []
    for svc in SERVICES:
        d = max((d for d in DRILLS if d["service"] == svc["id"]), key=lambda d: d["date"])
        s = score(d)
        state = "failed" if s["result"] == "failed" else "overdue" if s["overdue"] else "passed"
        rows.append({**svc, "drill": d["id"], "date": d["date"], "state": state, "rto_min": s["rto_min"],
                     "rpo_min": s["rpo_min"], "age_days": s["age_days"]})
    return rows
