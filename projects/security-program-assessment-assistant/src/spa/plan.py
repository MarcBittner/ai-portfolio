"""Posture scoring, prioritised program and owner-constrained schedule. Pure functions; no clock, no randomness."""
from __future__ import annotations

import math
import re
from datetime import date, timedelta

from spa.catalog import CONTROLS, FRAMEWORKS, OWNERS, controls_for, validate_frameworks
from spa.scan import scan

CREDIT = {"yes": 1.0, "partial": 0.5, "no": 0.0, "na": None}
URL_RE = re.compile(r"^https://[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+(/\S*)?$")


def check_evidence(url: str) -> str | None:
    """Return a reason the link is not usable as audit evidence, or None."""
    url = (url or "").strip()
    if not url:
        return "no evidence link"
    if len(url) > 300 or not URL_RE.match(url):
        return "not a valid https link"
    return None


def _status(answer: str, failing: bool) -> str:
    if failing and answer in ("yes", "partial"):
        return "contradicted"
    return {"yes": "implemented", "partial": "partial", "no": "missing", "na": "n/a"}.get(answer, "missing")


def assess(intake: dict, config_text: str = "", progress: dict | None = None) -> dict:
    frameworks = validate_frameworks(list(intake.get("frameworks") or []))
    progress = progress or {}
    findings = [f.dict() for f in scan(config_text)] if config_text.strip() else []
    scanned = bool(findings) or bool(config_text.strip())
    failing: dict[str, list[dict]] = {}
    for f in findings:
        failing.setdefault(f["control"], []).append(f)
    in_scope = controls_for(frameworks)
    answers = intake.get("answers") or {}

    rows, rejected = [], []
    for cid in in_scope:
        c = CONTROLS[cid]
        ans = answers.get(cid, "no")
        st = _status(ans, cid in failing)
        done = progress.get(cid)
        evidence = None
        if done is not None:
            why = check_evidence(done.get("evidence", ""))
            if why:
                rejected.append({"control": cid, "reason": why})
            else:
                evidence = done["evidence"].strip()
        claimed = CREDIT.get(ans) if st != "contradicted" else 0.5 * CREDIT[ans]
        if done is not None:
            claimed = 1.0
        scan_clean = scanned and cid not in failing and bool(c["infra"]) and cid in SCAN_COVERED
        evidenced = 1.0 if (evidence and done is not None) else (1.0 if scan_clean and ans == "yes" else 0.0)
        rows.append({
            "id": cid, "title": c["title"], "domain": c["domain"], "status": "done" if done is not None else st,
            "answer": ans, "risk": c["risk"], "effort": c["effort"], "owner": c["owner"], "deps": c["deps"],
            "refs": {f: c["refs"][f] for f in frameworks if f in c["refs"]}, "infra": c["infra"],
            "claimed": claimed or 0.0, "evidenced": evidenced,
            "evidence": evidence or ("config scan: no finding" if scan_clean and ans == "yes" and not done else None),
            "findings": failing.get(cid, []),
        })
    by_id = {r["id"]: r for r in rows}

    fw_scores = {}
    for f in frameworks:
        rel = [r for r in rows if f in r["refs"] and r["claimed"] is not None and r["status"] != "n/a"]
        wsum = sum(r["risk"] for r in rel) or 1
        fw_scores[f] = {
            "name": FRAMEWORKS[f], "controls": len(rel),
            "claimed": round(100 * sum(r["claimed"] * r["risk"] for r in rel) / wsum),
            "audit_ready": round(100 * sum(r["evidenced"] * r["risk"] for r in rel) / wsum),
        }

    gaps = [r for r in rows if r["status"] in ("missing", "partial", "contradicted") or (
        r["status"] == "implemented" and not r["evidenced"])]
    for r in gaps:
        hits = len(r["refs"])
        remaining = r["effort"] * (0.5 if r["status"] in ("partial", "contradicted") else 1.0)
        if r["status"] == "implemented":
            remaining = max(1.0, r["effort"] * 0.25)
        r["remaining"] = round(remaining, 1)
        boost = 1.5 if r["status"] == "contradicted" else 1.0
        r["priority"] = round(boost * r["risk"] * hits / math.sqrt(remaining), 2)
    plan = schedule(gaps, by_id, intake)
    return {
        "company": intake.get("company", ""), "frameworks": fw_scores, "rows": rows, "findings": findings,
        "contradictions": [r["id"] for r in rows if r["status"] == "contradicted"],
        "plan": plan, "rejected_evidence": rejected,
        "headline": headline(rows, fw_scores, plan),
    }


SCAN_COVERED = {"ENC-REST", "DATA-PUBLIC", "NET-ADMIN", "NET-PUBDB", "IAM-LEAST", "KEY-ROT", "LOG-AUDIT",
                "K8S-PRIV", "CHG-MGMT", "SEC-MGMT", "NET-SEG", "BCP-BACKUP"}


def schedule(gaps: list[dict], by_id: dict, intake: dict) -> dict:
    start = date.fromisoformat(intake.get("start_date", "2026-01-12"))
    target = int(intake.get("target_days", 90))
    free = {o: start for o in OWNERS}
    finish: dict[str, date] = {}
    gap_ids = {g["id"] for g in gaps}
    pending = sorted(gaps, key=lambda g: (-g["priority"], g["id"]))
    items = []
    while pending:
        ready = [g for g in pending if all(d not in gap_ids or d in finish for d in g["deps"])]
        g = ready[0]
        pending.remove(g)
        owner = g["owner"]
        begin = max([free[owner]] + [finish[d] for d in g["deps"] if d in finish])
        weeks = g["remaining"] / OWNERS[owner][1]
        due = begin + timedelta(days=max(1, math.ceil(weeks * 7)))
        free[owner] = due
        finish[g["id"]] = due
        day = (due - start).days
        items.append({"id": g["id"], "title": g["title"], "owner": owner, "owner_name": OWNERS[owner][0],
                      "start": begin.isoformat(), "due": due.isoformat(), "day": day, "effort": g["remaining"],
                      "priority": g["priority"], "status": g["status"],
                      "phase": "Days 0-30" if day <= 30 else "Days 31-60" if day <= 60 else "Days 61-90" if day <= 90 else "After day 90",
                      "after_target": day > target, "deps": [d for d in g["deps"] if d in gap_ids],
                      "action": ACTION[g["status"]]})
    load = {o: round(sum(i["effort"] for i in items if i["owner"] == o), 1) for o in OWNERS}
    return {"start": start.isoformat(), "target_days": target, "items": items, "owner_load_days": load,
            "late": [i["id"] for i in items if i["after_target"]]}


ACTION = {"missing": "Put the control in place", "partial": "Finish the partial control",
          "contradicted": "Fix the configuration the scan contradicts", "implemented": "Collect evidence for an auditor"}


def headline(rows: list[dict], fw: dict, plan: dict) -> dict:
    return {"controls_in_scope": len(rows), "gaps": len(plan["items"]),
            "contradictions": sum(1 for r in rows if r["status"] == "contradicted"),
            "claimed_min": min(v["claimed"] for v in fw.values()),
            "audit_ready_min": min(v["audit_ready"] for v in fw.values()),
            "late": len(plan["late"]), "last_due_day": max((i["day"] for i in plan["items"]), default=0)}
