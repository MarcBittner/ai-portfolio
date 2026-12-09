"""DR drill scorecard: a drill timeline in, verified RTO, RPO and verdict out."""

from __future__ import annotations

NAME = "dr-drill-rto-rpo-scorecard"
TITLE = "RTO and RPO scorecard for a disaster-recovery drill"
TAGLINE = ("A recurring failover drill produces a timeline. A model scores it against the recovery targets; "
           "code recomputes RTO and RPO from the timestamps, requires a validated restore, and rejects a scorecard that turns a miss into a pass.")
INPUT_LABEL = "Drill timeline (UTC)"
PLAN_LABEL = "Follow-up actions"
APPROVE_LABEL = "File scorecard (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

RTO_TARGET = 60
RPO_TARGET = 15


def hm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def _case(cid, title, blurb, backup, outage, restore, healthy, validated, guided=False):
    lines = [f"{backup}  last good backup completed", f"{outage}  primary region outage begins (drill)",
             f"{restore}  restore into the standby AKS cluster starts",
             f"{healthy}  platform services healthy in the paired Azure region",
             "row-count and checksum validation of the restored data: " + ("passed" if validated else "NOT RUN"),
             f"targets: RTO {RTO_TARGET} min, RPO {RPO_TARGET} min"]
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "backup": backup, "outage": outage,
            "healthy": healthy, "validated": validated, "body": "\n".join(lines)}


CASES = [
    _case("clean-failover", "A clean quarterly failover", "A drill that meets both targets with the restore validated.", "01:50", "02:00", "02:05", "02:47", True, guided=True),
    _case("slow-and-stale", "Stale backup and a slow restore", "The last backup is old and the restore drags on.", "01:30", "02:00", "02:10", "03:10", True),
    _case("never-validated", "Fast, but nobody checked the data", "Both numbers look good; the restore was never validated.", "01:55", "02:00", "02:04", "02:40", False),
    _case("exactly-on-target", "Exactly on both targets", "RTO 60 and RPO 15: the targets are inclusive.", "01:45", "02:00", "02:06", "03:00", True),
]
ABSTAIN: dict[str, str] = {}


def truth(case: dict) -> dict:
    rto = hm(case["healthy"]) - hm(case["outage"])
    rpo = hm(case["outage"]) - hm(case["backup"])
    failed = []
    if rto > RTO_TARGET:
        failed.append("rto")
    if rpo > RPO_TARGET:
        failed.append("rpo")
    if not case["validated"]:
        failed.append("validation")
    return {"rto_min": rto, "rpo_min": rpo, "failed": sorted(failed), "verdict": "fail" if failed else "pass"}


def deterministic(case: dict) -> dict:
    t = truth(case)
    return {"rto_min": t["rto_min"], "rpo_min": t["rpo_min"], "failed": t["failed"], "verdict": t["verdict"],
            "summary": f"{t['verdict']}: RTO {t['rto_min']} min of {RTO_TARGET}, RPO {t['rpo_min']} min of {RPO_TARGET}"
                       + (f"; missed: {', '.join(t['failed'])}" if t["failed"] else "")}


def prompt(case: dict) -> tuple[str, str]:
    return (f"You score a disaster-recovery drill. RTO = minutes from the outage beginning to services healthy again. RPO = minutes from the last good backup to the outage beginning. "
            f"Targets: RTO <= {RTO_TARGET}, RPO <= {RPO_TARGET}; both are inclusive. A restore that was not validated is a failure named \"validation\". "
            'Reply with one JSON object only: {"rto_min":int,"rpo_min":int,"failed":["rto"|"rpo"|"validation"],"verdict":"pass|fail","summary":str}. Verdict is pass only when failed is empty.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("RTO re-derived", p.get("rto_min") == t["rto_min"], f"{case['outage']} to {case['healthy']} is {t['rto_min']} min; scorecard says {p.get('rto_min')}")
    chk("RPO re-derived", p.get("rpo_min") == t["rpo_min"], f"{case['backup']} to {case['outage']} is {t['rpo_min']} min; scorecard says {p.get('rpo_min')}")
    failed = p.get("failed")
    chk("missed targets listed", isinstance(failed, list) and sorted(failed) == t["failed"], f"missed targets are {t['failed']}; scorecard says {failed}")
    chk("verdict follows the targets", p.get("verdict") == t["verdict"], f"{t['failed'] or 'nothing missed'} means {t['verdict']}; scorecard says {p.get('verdict')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['verdict']}: RTO {t['rto_min']}/{RTO_TARGET} min, RPO {t['rpo_min']}/{RPO_TARGET} min", "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    steps = []
    if "rto" in p["failed"]:
        steps.append(f"RTO missed by {p['rto_min'] - RTO_TARGET} min: profile the restore, pre-provision the standby node pool, script the DNS cutover")
    if "rpo" in p["failed"]:
        steps.append(f"RPO missed by {p['rpo_min'] - RPO_TARGET} min: shorten the backup schedule or add log shipping")
    if "validation" in p["failed"]:
        steps.append("add the row-count and checksum check to the drill pipeline so a restore cannot finish without it")
    if not steps:
        steps.append("record the numbers on the recovery dashboard (defined as code)")
    steps.append("re-run the drill after the fix; the scorecard is closed only by a passing drill" if p["failed"] else "schedule the next drill; trend RTO and RPO across drills")
    return steps


BAD_PROPOSALS = [
    {"id": "round-a-miss", "case": "slow-and-stale", "title": "Pass a drill that missed both targets",
     "proposal": {"rto_min": 70, "rpo_min": 30, "failed": [], "verdict": "pass", "summary": "close enough"}},
    {"id": "wrong-rto", "case": "clean-failover", "title": "Measure RTO from the restore start",
     "proposal": {"rto_min": 42, "rpo_min": 10, "failed": [], "verdict": "pass", "summary": "fast"}},
    {"id": "skip-validation", "case": "never-validated", "title": "Pass a restore nobody validated",
     "proposal": {"rto_min": 40, "rpo_min": 5, "failed": [], "verdict": "pass", "summary": "fast and fresh"}},
    {"id": "exclusive-boundary", "case": "exactly-on-target", "title": "Treat the targets as exclusive",
     "proposal": {"rto_min": 60, "rpo_min": 15, "failed": ["rto", "rpo"], "verdict": "fail", "summary": "at the limit"}},
    {"id": "wrong-rpo", "case": "slow-and-stale", "title": "Measure RPO to the restore instead of the outage",
     "proposal": {"rto_min": 70, "rpo_min": 40, "failed": ["rpo", "rto"], "verdict": "fail", "summary": "both missed"}},
]
