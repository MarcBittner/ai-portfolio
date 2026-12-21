"""Threat model built from the service inventory and each service's declared controls. Pure rules, no model."""

from __future__ import annotations

from typing import Any

from . import data


def _row(svc: dict[str, Any], rule: dict[str, Any]) -> dict[str, Any]:
    covered = bool(rule["covered"](svc))
    rating = data.rating_for(rule["likelihood"], rule["impact"])
    return {
        "id": f"{svc['id']}:{rule['id']}",
        "rule": rule["id"],
        "title": rule["title"],
        "stride": rule["stride"],
        "owasp": rule["owasp"],
        "cwe": rule["cwe"],
        "likelihood": rule["likelihood"],
        "impact": rule["impact"],
        "score": rule["likelihood"] * rule["impact"],
        "rating": rating,
        "covered": covered,
        "status": "covered" if covered else "open",
        "control": rule["control"],
        "why": rule["proof"](svc),
        "owner": svc["owner"],
        "due_days": data.SLA_DAYS[rating],
    }


def register(sid: str) -> dict[str, Any] | None:
    svc = data.service(sid)
    if svc is None:
        return None
    rows = [_row(svc, r) for r in data.THREAT_RULES if r["applies"](svc)]
    rows.sort(key=lambda r: (r["covered"], -r["score"], r["rule"]))
    open_rows = [r for r in rows if not r["covered"]]
    return {
        "app": {k: svc[k] for k in ("id", "name", "zone", "data", "criticality", "owner")},
        "rows": rows,
        "summary": {
            "triggered": len(rows),
            "open": len(open_rows),
            "covered": len(rows) - len(open_rows),
            "exposure": sum(r["score"] for r in open_rows),
            "worst": open_rows[0]["rating"] if open_rows else "None",
        },
    }


def portfolio() -> list[dict[str, Any]]:
    out = []
    for svc in data.SERVICES:
        reg = register(svc["id"])
        assert reg is not None
        s = reg["summary"]
        top = next((r for r in reg["rows"] if not r["covered"]), None)
        out.append({
            "id": svc["id"], "name": svc["name"], "zone": svc["zone"], "data": svc["data"],
            "criticality": svc["criticality"], "exposure": s["exposure"], "gaps": s["open"],
            "threats": s["triggered"], "worst": s["worst"],
            "why": (f"{s['open']} open of {s['triggered']} triggered; first gap: {top['title']} ({top['rating']})"
                    if top else f"all {s['triggered']} triggered threats have their control in place"),
        })
    out.sort(key=lambda a: (-a["exposure"], -a["criticality"], a["id"]))
    for i, a in enumerate(out, 1):
        a["order"] = i
    return out


def architecture() -> dict[str, Any]:
    names = {s["id"]: s["name"] for s in data.SERVICES}
    zones = []
    for z in data.ZONES:
        svcs = [s["name"] for s in data.SERVICES if s["zone"] == z["name"]]
        entry = {"id": z["id"], "name": z["name"], "note": z["note"], "services": svcs}
        if z.get("systems"):
            entry["systems"] = z["systems"]
        zones.append(entry)
    return {
        "zones": zones,
        "flows": data.FLOWS,
        "counts": {
            "services": len(data.SERVICES), "zones": len(data.ZONES), "flows": len(data.FLOWS),
            "threats": sum(1 for s in data.SERVICES for r in data.THREAT_RULES if r["applies"](s)),
            "controls": len({r["control"] for r in data.THREAT_RULES}),
            "services_by_id": names,
        },
    }


def register_csv(sid: str) -> str | None:
    reg = register(sid)
    if reg is None:
        return None
    head = "id,threat,stride,owasp,cwe,rating,status,owner,due_days,control"
    lines = [head]
    for r in reg["rows"]:
        vals = [r["id"], r["title"], r["stride"], r["owasp"], r["cwe"], r["rating"], r["status"],
                r["owner"], str(r["due_days"]), r["control"]]
        lines.append(",".join('"' + str(v).replace('"', '""') + '"' for v in vals))
    return "\n".join(lines) + "\n"


def pattern_doc(sid: str) -> str | None:
    reg = register(sid)
    if reg is None:
        return None
    app = reg["app"]
    open_rows = [r for r in reg["rows"] if not r["covered"]]
    lines = [
        f"# Secure design pattern: {app['name']}",
        "",
        f"Zone: {app['zone']} · Data: {app['data']} · Owner: {app['owner']} · Criticality: {app['criticality']}/5",
        "",
        "## Required controls",
    ]
    for r in reg["rows"]:
        mark = "x" if r["covered"] else " "
        lines.append(f"- [{mark}] {r['title']} ({r['cwe']}, {r['owasp']}): {r['control']}")
    lines += ["", "## Open items"]
    if not open_rows:
        lines.append("- None: every triggered threat has its control in place.")
    for r in open_rows:
        lines.append(f"- {r['rating']} by day {r['due_days']} ({r['owner']}): {r['title']} — {r['why']}")
    lines += ["", "## References", "- OWASP Top 10 2021 and OWASP API Security Top 10 2023",
              "- CWE / MITRE STRIDE", ""]
    return "\n".join(lines)
