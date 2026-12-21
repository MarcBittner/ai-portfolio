from __future__ import annotations

import copy

CAPACITY = {"internal": 10, "vendor": 13}
MAX_SPRINT = 3

BRIEF = {
    "title": "Lab results into the patient record",
    "decision": "Lab results arrive from the reference lab as HL7 v2, are stored as FHIR R4 Observation in a managed FHIR store on AWS, and the patient app reads them through our API.",
    "constraints": ["PHI work stays with staff covered by our BAA and US-based", "Infrastructure as code only", "Every vendor story needs an internal reviewer"],
}

STORIES = [
    {"id": "S1", "title": "Observation profile and field mapping document", "points": 3, "tags": ["fhir"], "owner": "internal", "sprint": 1, "deps": [], "ac": True, "priority": 1},
    {"id": "S2", "title": "CDK stack for the FHIR store and import job", "points": 5, "tags": ["infra"], "owner": "vendor", "sprint": 1, "deps": ["S1"], "ac": True, "priority": 2},
    {"id": "S3", "title": "Patient lookup by medical record number", "points": 5, "tags": ["phi", "backend"], "owner": "vendor", "sprint": 2, "deps": ["S1"], "ac": True, "priority": 3},
    {"id": "S4", "title": "Result ingestion Lambda: HL7 v2 to Observation", "points": 8, "tags": ["integration", "phi"], "owner": "vendor", "sprint": 1, "deps": ["S2"], "ac": False, "priority": 4},
    {"id": "S5", "title": "Results list screen in the patient app", "points": 5, "tags": ["ui"], "owner": "vendor", "sprint": 1, "deps": [], "ac": True, "priority": 5},
    {"id": "S6", "title": "Release checklist and rollback runbook", "points": 3, "tags": ["process"], "owner": "internal", "sprint": 1, "deps": [], "ac": True, "priority": 6},
    {"id": "S7", "title": "Audit log of who read which result", "points": 5, "tags": ["phi", "backend"], "owner": "internal", "sprint": 1, "deps": [], "ac": True, "priority": 2},
]

MESSAGES = {
    "phi_vendor": "{id} touches PHI and sits with the vendor: outside the BAA rule",
    "no_ac": "{id} has no acceptance criteria: the vendor cannot be held to it",
    "order": "{id} is planned in sprint {sprint} but depends on {dep}, which lands in sprint {dep_sprint}",
    "dep_unscheduled": "{id} depends on {dep}, which is not scheduled",
    "capacity": "{owner} team is over capacity in sprint {sprint}: {used} of {cap} points",
}


def check(stories: list[dict]) -> list[dict]:
    by = {s["id"]: s for s in stories}
    out: list[dict] = []
    for s in stories:
        if s["sprint"] == 0:
            continue
        if s["owner"] == "vendor" and "phi" in s["tags"]:
            out.append({"code": "phi_vendor", "id": s["id"]})
        if not s["ac"]:
            out.append({"code": "no_ac", "id": s["id"]})
        for d in s["deps"]:
            dep = by.get(d)
            if dep is None or dep["sprint"] == 0:
                out.append({"code": "dep_unscheduled", "id": s["id"], "dep": d})
            elif dep["sprint"] >= s["sprint"]:
                out.append({"code": "order", "id": s["id"], "dep": d, "sprint": s["sprint"], "dep_sprint": dep["sprint"]})
    for owner, cap in CAPACITY.items():
        for sp in range(1, MAX_SPRINT + 1):
            used = sum(s["points"] for s in stories if s["owner"] == owner and s["sprint"] == sp)
            if used > cap:
                out.append({"code": "capacity", "owner": owner, "sprint": sp, "used": used, "cap": cap})
    for i in out:
        i["text"] = MESSAGES[i["code"]].format(**i)
    return out


def fix_step(stories: list[dict], issue: dict) -> str:
    by = {s["id"]: s for s in stories}
    code = issue["code"]
    if code == "phi_vendor":
        by[issue["id"]]["owner"] = "internal"
        return f"{issue['id']}: moved to the internal team"
    if code in ("no_ac", "dep_unscheduled"):
        by[issue["id"]]["sprint"] = 0
        why = "returned for acceptance criteria" if code == "no_ac" else "held until its dependency is scheduled"
        return f"{issue['id']}: pulled from the sprint, {why}"
    if code == "order":
        s = by[issue["id"]]
        s["sprint"] = by[issue["dep"]]["sprint"] + 1
        if s["sprint"] > MAX_SPRINT:
            s["sprint"] = 0
        return f"{s['id']}: moved after {issue['dep']} (sprint {s['sprint'] or 'backlog'})"
    pool = [s for s in stories if s["owner"] == issue["owner"] and s["sprint"] == issue["sprint"]]
    s = max(pool, key=lambda x: (x["priority"], x["points"]))
    s["sprint"] = s["sprint"] + 1 if s["sprint"] < MAX_SPRINT else 0
    return f"{s['id']}: lowest priority in an overfull sprint, moved to {'sprint ' + str(s['sprint']) if s['sprint'] else 'the backlog'}"


def propose_fixes(stories: list[dict]) -> tuple[list[dict], list[str]]:
    work = copy.deepcopy(stories)
    log: list[str] = []
    for _ in range(40):
        issues = check(work)
        if not issues:
            break
        log.append(fix_step(work, issues[0]))
    return work, log


def summary(stories: list[dict]) -> dict:
    load: dict = {}
    for owner in CAPACITY:
        for sp in range(1, MAX_SPRINT + 1):
            load[f"{owner}:{sp}"] = sum(s["points"] for s in stories if s["owner"] == owner and s["sprint"] == sp)
    return {"load": load, "capacity": CAPACITY}
