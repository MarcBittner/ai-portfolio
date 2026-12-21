"""Triage and remediation register: merge findings from every source, rank by real-world risk and business
impact, assign a deadline by severity, and validate closure or acceptance decisions."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from . import assess, cicd, cvss, data

CI_VECTORS = {
    "vulnerable_dependency": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
    "dependency_confusion": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H",
}

ASSET_FALLBACK = {"name": "Fleet services (shared)", "owner": "Platform", "criticality": 4, "internet_facing": True}
HIGH_SEV = {"Critical", "High"}


def _asset_meta(asset: str) -> dict[str, Any]:
    svc = data.service(asset)
    if svc is None:
        return ASSET_FALLBACK
    return {"name": svc["name"], "owner": svc["owner"], "criticality": svc["criticality"],
            "internet_facing": bool(svc.get("internet_facing"))}


@lru_cache(maxsize=1)
def _build_register() -> dict[str, Any]:
    merged = assess.merge_with_whitebox(assess.run()["findings"])
    ci = cicd.scan({k["id"]: True for k in cicd.KNOBS})
    live_ci = [i for i in ci["items"] if i["reported"]]

    rows: dict[tuple[str, str], dict[str, Any]] = {}
    for f in merged:
        meta = _asset_meta(f["asset"])
        srcs = list(f["sources"])
        for item in live_ci:
            if item["class"] == f["class"] and item["asset"] == f["asset"]:
                tag = f"ci:{item['tool']}"
                if tag not in srcs:
                    srcs.append(tag)
        rows[(f["class"], f["asset"])] = {
            "class": f["class"], "asset": f["asset"], "title": f["title"], "severity": f["severity"],
            "cvss": f["cvss"], "score": f["score"], "cwe": f["cwe"], "owasp": f["owasp"], "why": f["why"],
            "sources": sorted(srcs), "corroborated": len(srcs) > 1, "whitebox": f["whitebox"],
            "assessment": f["assessment"], "meta": meta,
        }

    for item in live_ci:
        key = (item["class"], item["asset"])
        if key in rows:
            tag = f"ci:{item['tool']}"
            if tag not in rows[key]["sources"]:
                rows[key]["sources"].append(tag)
                rows[key]["sources"].sort()
            continue
        meta = _asset_meta(item["asset"])
        vector = CI_VECTORS.get(item["class"], "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N")
        rated = cvss.rated(vector)
        rows[key] = {
            "class": item["class"], "asset": item["asset"], "title": item["title"],
            "severity": rated["severity"], "cvss": rated["vector"], "score": rated["score"],
            "cwe": "CWE-1104" if item["tool"] == "sca" else "CWE-798",
            "owasp": "A08:2021 Software and Data Integrity Failures",
            "why": item["title"], "sources": [f"ci:{item['tool']}"], "corroborated": False, "whitebox": [],
            "assessment": [], "meta": meta,
        }

    register = []
    for row in rows.values():
        meta = row["meta"]
        exposure_factor = 1.2 if meta["internet_facing"] else 1.0
        criticality_factor = 0.5 + meta["criticality"] / 10
        priority = round(float(row["score"]) * exposure_factor * criticality_factor, 1)
        register.append({
            **{k: v for k, v in row.items() if k != "meta"},
            "service": meta["name"], "owner": meta["owner"], "criticality": meta["criticality"],
            "exposure_factor": exposure_factor, "priority": priority,
            "priority_reason": f"CVSS {row['score']} x exposure {exposure_factor} x criticality {criticality_factor:.1f}",
            "due_days": data.SLA_DAYS[row["severity"]],
        })
    register.sort(key=lambda r: (-r["priority"], -float(r["score"]), r["class"], r["asset"]))
    for i, r in enumerate(register, 1):
        r["id"] = f"TR-{i:02d}"
    return {"findings": register}


def build_register() -> dict[str, Any]:
    return _build_register()


def finding_by_id(fid: str) -> dict[str, Any] | None:
    return next((f for f in build_register()["findings"] if f["id"] == fid), None)


def decide(finding: dict[str, Any], action: str, note: str = "", approver: str = "", evidence: str = "",
           days: int = 0) -> dict[str, Any]:
    errors: list[str] = []
    action = (action or "").strip().lower()
    note = (note or "").strip()
    approver = (approver or "").strip()
    evidence = (evidence or "").strip()
    status = "open"
    if action not in ("mitigate", "accept", "close"):
        errors.append("action must be mitigate, accept or close")
    elif action == "mitigate":
        if not note:
            errors.append("a mitigation plan is required")
        status = "mitigating"
    elif action == "close":
        if not evidence:
            errors.append("closing a finding needs evidence")
        status = "closed"
    else:
        if not note:
            errors.append("accepting a risk needs a reason")
        if not approver:
            errors.append("accepting a risk needs an approver")
        elif approver.lower() == finding["owner"].lower() or approver.lower() in finding["owner"].lower().split():
            errors.append(f"a critical or high risk needs an approver outside the owning team ({finding['owner']})"
                          if finding["severity"] in HIGH_SEV else
                          f"the approver must not be the owning team ({finding['owner']})")
        if not isinstance(days, int) or not 1 <= days <= 90:
            errors.append("an acceptance needs an expiry between 1 and 90 days")
        status = "accepted"
    decision = {"finding": finding["id"], "action": action, "note": note, "approver": approver,
                "evidence": evidence, "days": days if isinstance(days, int) else 0, "status": status}
    return {"ok": not errors, "errors": errors, "decision": decision if not errors else None}


def rollup(decisions: dict[str, dict[str, Any]]) -> dict[str, Any]:
    reg = build_register()["findings"]
    by_id = {f["id"]: f for f in reg}
    errors: list[str] = []
    statuses: dict[str, str] = {}
    for fid, dec in (decisions or {}).items():
        f = by_id.get(fid)
        if f is None:
            errors.append(f"unknown finding {fid}")
            continue
        out = decide(f, dec.get("action", ""), dec.get("note", ""), dec.get("approver", ""),
                     dec.get("evidence", ""), dec.get("days", 0))
        if not out["ok"]:
            errors.extend(f"{fid}: {e}" for e in out["errors"])
        else:
            statuses[fid] = out["decision"]["status"]
    counts = {"total": len(reg), "closed": 0, "accepted": 0, "mitigating": 0, "open": 0}
    remaining = 0.0
    for f in reg:
        st = statuses.get(f["id"], "open")
        counts[st] += 1
        if st != "closed":
            remaining += f["priority"]
    return {**counts, "exposure_total": round(sum(f["priority"] for f in reg), 1),
            "exposure_remaining": round(remaining, 1), "errors": errors}


def register_csv() -> str:
    reg = build_register()["findings"]
    head = "id,asset,class,severity,cvss,priority,due_days,owner,sources,title"
    lines = [head]
    for r in reg:
        vals = [r["id"], r["asset"], r["class"], r["severity"], r["score"], r["priority"], r["due_days"],
                r["owner"], " ".join(r["sources"]), r["title"]]
        lines.append(",".join('"' + str(v).replace('"', '""') + '"' for v in vals))
    return "\n".join(lines) + "\n"
