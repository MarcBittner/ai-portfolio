import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

DATA = Path(__file__).parent / "data"
AS_OF = date(2026, 11, 30)
STALE_DAYS = 365
DEADLINE_DAYS = {"P1": 30, "P2": 60, "P3": 90}
CRIT = {"high": 3, "med": 2, "low": 1}
WEIGHT = {"covered": 0, "stale": 2, "partial": 2, "exception": 3, "missing": 3}
STATUS_LABEL = {"covered": "Covered", "partial": "Design only", "stale": "Evidence out of date",
                "exception": "Exception found", "missing": "No evidence"}


def load(name: str):
    return json.loads((DATA / name).read_text())


CONTROLS: list[dict] = load("controls.json")
EVIDENCE: list[dict] = load("evidence.json")
SCENARIOS: list[dict] = load("scenarios.json")
BY_ID = {c["id"]: c for c in CONTROLS}
FRAMEWORKS = sorted({f for c in CONTROLS for f in c["frameworks"]})


def _norm(text: str) -> tuple[str, list[str]]:
    low = " " + re.sub(r"[^a-z0-9-]+", " ", text.lower()) + " "
    return low, low.split()


def _hit(term: str, low: str, tokens: list[str]) -> bool:
    if " " in term.rstrip():
        return term in low
    if len(term) < 4:
        return term in tokens
    return any(t.startswith(term) for t in tokens)


def trigger(text: str) -> list[dict]:
    """Controls a change touches, with the words that matched. Plain code, no model."""
    low, tokens = _norm(text)
    out = []
    for c in CONTROLS:
        hits = [t.strip() for t in c["triggers"] if _hit(t, low, tokens)]
        if hits:
            out.append({"control": c["id"], "matched": hits})
    return out


def evidence_for(cid: str) -> list[dict]:
    return [e for e in EVIDENCE if cid in e["controls"]]


def age_days(d: str) -> int:
    return (AS_OF - date.fromisoformat(d)).days


@dataclass
class Verdict:
    status: str
    reason: str
    evidence: list[str]


def assess_control(cid: str) -> Verdict:
    """Design vs operating effectiveness, from the evidence register alone."""
    items = evidence_for(cid)
    if not items:
        return Verdict("missing", "No evidence on file for this control.", [])
    ids = [e["id"] for e in items]
    operating = [e for e in items if e["kind"] == "operating"]
    if not operating:
        return Verdict("partial", "A policy or procedure exists but nothing shows it operating.", ids)
    bad = [e for e in operating if e["result"] != "pass"]
    if bad:
        return Verdict("exception", f"{bad[0]['id']} reports an exception: {bad[0]['note']}", ids)
    newest = min(operating, key=lambda e: age_days(e["date"]))
    if age_days(newest["date"]) > STALE_DAYS:
        return Verdict("stale", f"Newest operating evidence ({newest['id']}) is {age_days(newest['date'])} days old; "
                       f"the limit is {STALE_DAYS}.", ids)
    return Verdict("covered", f"{newest['id']} shows it operating ({age_days(newest['date'])} days old).", ids)


def priority(crit: str, status: str) -> str | None:
    score = CRIT[crit] * WEIGHT[status]
    if score == 0:
        return None
    return "P1" if score >= 9 else "P2" if score >= 6 else "P3"


def assess(text: str) -> dict:
    findings = []
    for t in trigger(text):
        c = BY_ID[t["control"]]
        v = assess_control(c["id"])
        pr = priority(c["criticality"], v.status)
        findings.append({
            "control": c["id"], "title": c["title"], "theme": c["theme"], "criticality": c["criticality"],
            "requirement": c["requirement"], "frameworks": c["frameworks"], "matched": t["matched"],
            "status": v.status, "status_label": STATUS_LABEL[v.status], "reason": v.reason,
            "evidence": [e for e in EVIDENCE if e["id"] in v.evidence],
            "priority": pr, "due_days": DEADLINE_DAYS.get(pr) if pr else None,
            "owner": c["owner"], "remediation": c["fix"] if pr else "",
        })
    findings.sort(key=lambda f: (f["priority"] or "Z", f["control"]))
    return {"findings": findings, "summary": summarize(findings)}


def summarize(findings: list[dict]) -> dict:
    gaps = [f for f in findings if f["priority"]]
    counts = {s: sum(1 for f in findings if f["status"] == s) for s in WEIGHT}
    per_fw = {}
    for fw in FRAMEWORKS:
        rel = [f for f in findings if fw in f["frameworks"]]
        if rel:
            per_fw[fw] = {"applicable": len(rel), "gaps": sum(1 for f in rel if f["priority"]),
                          "refs": sorted({r for f in rel if f["priority"] for r in f["frameworks"][fw]})}
    return {"controls": len(findings), "gaps": len(gaps), "counts": counts, "by_framework": per_fw,
            "by_priority": {p: sum(1 for f in gaps if f["priority"] == p) for p in DEADLINE_DAYS}}
