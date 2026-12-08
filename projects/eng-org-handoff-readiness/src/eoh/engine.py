import math
from collections import Counter
from copy import deepcopy

from eoh.library import (
    CANDIDATES,
    DIMENSIONS,
    EVAL_CASES,
    EVAL_CLASSES,
    FIXES,
    HIRE_BAR,
    INTERVIEWERS,
    ORG,
    RECON,
    REQUIRED_GATE,
    SYSTEMS,
)

CODES = {
    "CRED": "Root credential held by one person",
    "OWNER": "No named owner",
    "RUNBOOK": "No runbook",
    "EXIT": "Runbook never exercised by someone who did not write it",
    "ONCALL": "No named on-call owner",
    "GATE": "Release gate missing for this kind of system",
    "AUDIT": "PHI system without an audit log",
    "ENC": "PHI system not encrypted at rest",
    "REVIEW": "PHI access review older than 90 days",
}
PHI_CODES = {"AUDIT", "ENC", "REVIEW"}
BY_ID = {s["id"]: s for s in SYSTEMS}


def apply_fixes(systems: list[dict], done: set[str]) -> list[dict]:
    out = deepcopy(systems)
    for s in out:
        if f"{s['id']}:CRED" in done:
            s["cred"] = ORG
        if f"{s['id']}:OWNER" in done:
            s["owner"] = "Platform"
        if f"{s['id']}:RUNBOOK" in done:
            s["rb"], s["rb_author"] = True, "new-owner"
        if f"{s['id']}:EXIT" in done and s["rb"]:
            s["rb_tested_by"] = "independent-engineer"
        if f"{s['id']}:GATE" in done:
            s["gate"] = REQUIRED_GATE[s["kind"]]
        if f"{s['id']}:AUDIT" in done:
            s["audit"] = True
    return out


def _is_person(holder: str) -> bool:
    return holder != ORG


def system_findings(s: dict) -> list[str]:
    f = []
    if _is_person(s["cred"]):
        f.append("CRED")
    if not s["owner"]:
        f.append("OWNER")
    if not s["rb"]:
        f.append("RUNBOOK")
    elif not s["rb_tested_by"] or s["rb_tested_by"] == s["rb_author"]:
        f.append("EXIT")
    if not s["oncall"]:
        f.append("ONCALL")
    if s["gate"] != REQUIRED_GATE[s["kind"]]:
        f.append("GATE")
    if s["phi"]:
        if not s["audit"]:
            f.append("AUDIT")
        if not s["enc"]:
            f.append("ENC")
        if s["review_days"] > 90:
            f.append("REVIEW")
    return f


def findings(systems: list[dict]) -> list[dict]:
    rows = []
    for s in systems:
        for code in system_findings(s):
            sev = "high" if s["phi"] and (code in PHI_CODES or code == "CRED") else "med"
            rows.append({"system": s["id"], "name": s["name"], "code": code, "title": CODES[code], "severity": sev,
                         "phi": s["phi"], "fix": FIXES.get(f"{s['id']}:{code}")})
    rows.sort(key=lambda r: (r["severity"] != "high", r["system"], r["code"]))
    return rows


def _frac(n: int, d: int) -> dict:
    return {"n": n, "of": d, "met": n == d}


def milestones(systems: list[dict]) -> list[dict]:
    n = len(systems)
    phi = [s for s in systems if s["phi"]]
    cal = calibration()
    items = [
        ("30", "Credentials held by the organization, not a person", _frac(sum(not _is_person(s["cred"]) for s in systems), n)),
        ("30", "Every production system has a named owner", _frac(sum(bool(s["owner"]) for s in systems), n)),
        ("30", "Interviewers calibrated (no interviewer more than 0.5 off the panel)",
         _frac(sum(abs(i["offset"]) <= 0.5 for i in cal["interviewers"]), len(INTERVIEWERS))),
        ("60", "Release gate in force for each system", _frac(sum(s["gate"] == REQUIRED_GATE[s["kind"]] for s in systems), n)),
        ("60", "On-call rota with a named owner for each system", _frac(sum(bool(s["oncall"]) for s in systems), n)),
        ("90", "Runbook passed an exit test by someone who did not write it",
         _frac(sum(bool(s["rb"] and s["rb_tested_by"] and s["rb_tested_by"] != s["rb_author"]) for s in systems), n)),
        ("90", "PHI systems pass the controls an audit would sample (encryption, audit log, review under 90 days)",
         _frac(sum(s["enc"] and s["audit"] and s["review_days"] <= 90 for s in phi), len(phi))),
    ]
    return [{"by_day": d, "item": t} | f for d, t, f in items]


def readiness(done: set[str]) -> dict:
    systems = apply_fixes(SYSTEMS, done)
    ms = milestones(systems)
    total = sum(m["n"] for m in ms)
    of = sum(m["of"] for m in ms)
    return {"systems": systems, "findings": findings(systems), "milestones": ms,
            "score": round(100 * total / of), "met": sum(m["met"] for m in ms), "of": len(ms),
            "by_code": dict(Counter(f["code"] for f in findings(systems)))}


def eval_gate(release: str) -> dict:
    rows = []
    for cls, spec in EVAL_CLASSES.items():
        cases = [c for c in EVAL_CASES if c["cls"] == cls]
        ok = sum(c[release] for c in cases)
        rows.append({"cls": cls, "label": spec["label"], "correct": ok, "of": len(cases), "rate": round(ok / len(cases), 3),
                     "min": spec["min"], "pass": ok / len(cases) >= spec["min"],
                     "failed_cases": [c["id"] for c in cases if not c[release]]})
    bad = [r for r in rows if not r["pass"]]
    return {"release": release, "classes": rows, "verdict": "BLOCK" if bad else "ALLOW",
            "reasons": [f"{r['cls']}: {r['correct']} of {r['of']} correct, minimum {round(r['min'] * 100)}%" for r in bad]}


def recon_gate() -> list[dict]:
    out = []
    for name, r in RECON.items():
        delta = round(math.fsum(r["sum_src"]) - math.fsum(r["sum_dst"]), 2)
        reasons = []
        if r["rows_src"] != r["rows_dst"]:
            reasons.append(f"{r['rows_src'] - r['rows_dst']} rows missing after load")
        if abs(delta) > 0.01:
            reasons.append(f"totals differ by {delta}")
        out.append({"load": name, "rows_src": r["rows_src"], "rows_dst": r["rows_dst"], "delta": delta,
                    "verdict": "BLOCK" if reasons else "ALLOW", "reasons": reasons})
    return out


def calibration() -> dict:
    means = {i: [sum(c["scores"][i]) / len(DIMENSIONS) for c in CANDIDATES] for i in INTERVIEWERS}
    panel = math.fsum(math.fsum(v) for v in means.values()) / (len(INTERVIEWERS) * len(CANDIDATES))
    offs = {i: math.fsum(v) / len(v) - panel for i, v in means.items()}
    need = len(INTERVIEWERS) // 2 + 1
    rows = []
    for k, c in enumerate(CANDIDATES):
        raw_votes = sum(means[i][k] >= HIRE_BAR for i in INTERVIEWERS)
        adj_votes = sum(round(means[i][k] - offs[i], 2) >= HIRE_BAR for i in INTERVIEWERS)
        weakest = DIMENSIONS[min(range(len(DIMENSIONS)), key=lambda d: sum(c["scores"][i][d] for i in INTERVIEWERS))]
        rows.append({"id": c["id"], "name": c["name"], "raw_votes": raw_votes, "adj_votes": adj_votes,
                     "raw_hire": raw_votes >= need, "hire": adj_votes >= need, "weakest": weakest,
                     "means": {i: round(means[i][k], 2) for i in INTERVIEWERS},
                     "adjusted": {i: round(means[i][k] - offs[i], 2) for i in INTERVIEWERS}})
    return {"bar": HIRE_BAR, "need": need, "dimensions": DIMENSIONS, "candidates": rows,
            "interviewers": [{"name": i, "mean": round(math.fsum(means[i]) / len(means[i]), 2), "offset": round(offs[i], 2)}
                             for i in INTERVIEWERS]}


def selftest() -> list[dict]:
    """Labelled mini-systems: each states the finding codes the rules must return."""
    base = {"id": "T", "name": "t", "kind": "service", "phi": False, "owner": "Platform", "cred": ORG, "rb": True,
            "rb_author": "a", "rb_tested_by": "b", "oncall": "a", "gate": "acceptance", "enc": True, "audit": True,
            "review_days": 0}
    cases = [
        ("clean service", {}, []),
        ("personal credential", {"cred": "someone"}, ["CRED"]),
        ("owner missing", {"owner": None}, ["OWNER"]),
        ("runbook missing", {"rb": False, "rb_author": None, "rb_tested_by": None}, ["RUNBOOK"]),
        ("author tested own runbook", {"rb_tested_by": "a"}, ["EXIT"]),
        ("runbook never tested", {"rb_tested_by": None}, ["EXIT"]),
        ("no on-call", {"oncall": None}, ["ONCALL"]),
        ("ml without eval set", {"kind": "ml", "gate": "acceptance"}, ["GATE"]),
        ("ml with eval set", {"kind": "ml", "gate": "eval-set"}, []),
        ("data without reconciliation", {"kind": "data", "gate": None}, ["GATE"]),
        ("phi without audit log", {"phi": True, "audit": False}, ["AUDIT"]),
        ("phi unencrypted", {"phi": True, "enc": False}, ["ENC"]),
        ("phi review stale", {"phi": True, "review_days": 91}, ["REVIEW"]),
        ("phi review at 90 days", {"phi": True, "review_days": 90}, []),
        ("non-phi stale review ignored", {"review_days": 400, "audit": False}, []),
        ("everything wrong", {"phi": True, "cred": "x", "owner": None, "rb": False, "oncall": None, "gate": None,
                              "enc": False, "audit": False, "review_days": 200},
         ["CRED", "OWNER", "RUNBOOK", "ONCALL", "GATE", "AUDIT", "ENC", "REVIEW"]),
    ]
    rows = []
    for name, patch, want in cases:
        got = system_findings(base | patch)
        rows.append({"case": name, "want": want, "got": got, "ok": sorted(got) == sorted(want)})
    return rows


def evalset() -> dict:
    rows = selftest()
    per = {}
    for code in CODES:
        tp = sum(code in r["want"] and code in r["got"] for r in rows)
        fp = sum(code not in r["want"] and code in r["got"] for r in rows)
        fn = sum(code in r["want"] and code not in r["got"] for r in rows)
        per[code] = {"tp": tp, "fp": fp, "fn": fn}
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "per_code": per,
            "gate": "all labelled cases pass", "ok": all(r["ok"] for r in rows)}
