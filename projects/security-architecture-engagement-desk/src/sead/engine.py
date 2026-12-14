import csv
import io
import math

from sead.catalogue import APPS, BY_APP, CONTROLS, DATA_IMPACT, THREATS

DUE_DAYS = {"Critical": 30, "High": 60, "Medium": 90, "Low": 180}
ORDER = ["Critical", "High", "Medium", "Low"]


def rating(score: int) -> str:
    if score >= 20:
        return "Critical"
    if score >= 12:
        return "High"
    if score >= 6:
        return "Medium"
    return "Low"


def _impact(app: dict, threat: dict) -> int:
    base = DATA_IMPACT[app["data"]]
    if threat["id"] == "TH-11":
        return app["criticality"]
    if threat["id"] in ("TH-08", "TH-13"):
        return max(base, 3)
    return base


def threat_model(app: dict) -> list[dict]:
    rows = []
    for t in THREATS:
        if not t["when"](app):
            continue
        likelihood = min(5, t["likelihood"] + (1 if app["internet"] else 0))
        impact = _impact(app, t)
        inherent = likelihood * impact
        covered = t["control"] in app["controls"]
        residual = max(1, math.ceil(inherent * 0.3)) if covered else inherent
        ctl = CONTROLS[t["control"]]
        rows.append({
            "id": f"{app['id']}:{t['id']}", "threat": t["id"], "title": t["title"], "stride": t["stride"], "owasp": t["owasp"],
            "control_key": t["control"], "control": ctl["name"], "covered": covered,
            "likelihood": likelihood, "impact": impact, "inherent": inherent, "inherent_rating": rating(inherent),
            "residual": residual, "residual_rating": rating(residual),
            "due_days": None if covered else DUE_DAYS[rating(inherent)],
            "owner": app["owner"], "frameworks": {k: ctl[k] for k in ("nist", "cis", "ccm", "iso")},
            "proof": ctl["proof"],
        })
    rows.sort(key=lambda r: (r["covered"], -r["inherent"], r["threat"]))
    return rows


def app_summary(app: dict) -> dict:
    rows = threat_model(app)
    gaps = [r for r in rows if not r["covered"]]
    exposure = sum(r["inherent"] for r in gaps)
    worst = max((r["inherent"] for r in gaps), default=0)
    return {
        "id": app["id"], "name": app["name"], "kind": app["kind"], "cloud": app["cloud"], "data": app["data"], "owner": app["owner"],
        "internet": app["internet"], "blurb": app["blurb"], "threats": len(rows), "gaps": len(gaps), "exposure": exposure,
        "worst": rating(worst) if gaps else "None", "worst_score": worst,
    }


def portfolio() -> list[dict]:
    items = [app_summary(a) for a in APPS]
    items.sort(key=lambda s: (-s["exposure"], s["id"]))
    for i, s in enumerate(items, 1):
        s["order"] = i
        s["why"] = _why(s)
    return items


def _why(s: dict) -> str:
    bits = [f"{s['gaps']} open of {s['threats']} threats", f"{s['data']} data"]
    bits.append("internet-facing" if s["internet"] else "internal only")
    if s["worst"] != "None":
        bits.append(f"worst gap {s['worst']}")
    return ", ".join(bits)


def register(app_id: str) -> list[dict]:
    return threat_model(BY_APP[app_id])


def register_csv(app_id: str) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "threat", "stride", "owasp", "inherent", "rating", "control", "covered", "residual", "owner", "due_days", "nist", "cis", "ccm", "iso"])
    for r in register(app_id):
        f = r["frameworks"]
        w.writerow([r["id"], r["title"], r["stride"], r["owasp"], r["inherent"], r["inherent_rating"], r["control"], r["covered"],
                    r["residual"], r["owner"], r["due_days"] or "", f["nist"], f["cis"], f["ccm"], f["iso"]])
    return out.getvalue()


def validate_decision(row: dict, d: dict) -> str | None:
    action = d.get("action")
    note = (d.get("note") or "").strip()
    if action not in ("mitigate", "accept"):
        return "action must be mitigate or accept"
    if row["covered"]:
        return "this risk already has its control"
    if len(note) < 10:
        return "evidence or justification of at least 10 characters is required" if action == "mitigate" else "a written justification is required"
    if action == "accept" and row["inherent_rating"] in ("Critical", "High"):
        approver = (d.get("approver") or "").strip()
        if not approver:
            return f"a {row['inherent_rating']} risk needs a named approver outside the owning team"
        if approver.lower() == row["owner"].lower():
            return "the approver cannot be the owning team"
    return None


def status_update(decisions: dict[str, dict]) -> dict:
    errors = {}
    rows = []
    for a in APPS:
        rows.extend(threat_model(a))
    by_id = {r["id"]: r for r in rows}
    applied = {}
    for rid, d in decisions.items():
        row = by_id.get(rid)
        if not row:
            errors[rid] = "unknown risk"
            continue
        err = validate_decision(row, d)
        if err:
            errors[rid] = err
        else:
            applied[rid] = d["action"]
    gaps = [r for r in rows if not r["covered"]]
    open_ = [r for r in gaps if r["id"] not in applied]
    closed = [r for r in gaps if applied.get(r["id"]) == "mitigate"]
    accepted = [r for r in gaps if applied.get(r["id"]) == "accept"]
    by_rating = {k: sum(1 for r in open_ if r["inherent_rating"] == k) for k in ORDER}
    rag = "Red" if by_rating["Critical"] else "Amber" if by_rating["High"] else "Green"
    exposure_before = sum(r["inherent"] for r in gaps)
    exposure_after = sum(r["inherent"] for r in open_) + sum(r["inherent"] for r in accepted)
    top = sorted(open_, key=lambda r: (-r["inherent"], r["id"]))[:3]
    lines = [
        f"Overall: {rag}. {len(open_)} of {len(gaps)} gaps still open; {len(closed)} closed with evidence; {len(accepted)} accepted in writing.",
        "Open by rating: " + ", ".join(f"{by_rating[k]} {k}" for k in ORDER) + ".",
        f"Exposure score {exposure_before} at start, {exposure_after} now" + (" (accepted risks still count)." if accepted else "."),
    ]
    for r in top:
        lines.append(f"Next: {r['id'].split(':')[0]} — {r['title']} ({r['inherent_rating']}, due in {r['due_days']} days, owner {r['owner']}).")
    return {
        "rag": rag, "open": len(open_), "gaps": len(gaps), "closed": len(closed), "accepted": len(accepted), "by_rating": by_rating,
        "exposure_before": exposure_before, "exposure_after": exposure_after, "lines": lines, "errors": errors,
        "percent_closed": round(100 * len(closed) / len(gaps)) if gaps else 100,
    }


def pattern_doc(app_id: str) -> str:
    app = BY_APP[app_id]
    rows = threat_model(app)
    out = [f"# Secure design pattern: {app['name']}", "",
           f"Scope: {app['blurb']}", "",
           f"Hosting: {app['cloud']}. Data class: {app['data']}. Exposure: {'internet-facing' if app['internet'] else 'internal'}. Sign-in: {app['auth']}.", "",
           "## Required controls", ""]
    seen = []
    for r in rows:
        if r["control_key"] in seen:
            continue
        seen.append(r["control_key"])
        state = "in place" if r["covered"] else "TO BUILD"
        f = r["frameworks"]
        out.append(f"- **{r['control']}** ({state}). Answers {r['threat']} {r['title'].lower()}. "
                   f"NIST 800-53 {f['nist']} · CIS v8 {f['cis']} · CSA CCM {f['ccm']} · ISO 27001 {f['iso']}.")
    out += ["", "## How each control is proven", ""]
    for key in seen:
        out.append(f"- {CONTROLS[key]['name']}: {CONTROLS[key]['proof']}")
    gaps = [r for r in rows if not r["covered"]]
    out += ["", "## Open before release", ""]
    if gaps:
        for r in gaps:
            out.append(f"- {r['inherent_rating']}: {r['title']} — owner {r['owner']}, due in {r['due_days']} days.")
    else:
        out.append("- None. Every triggered threat has its control.")
    out += ["", "## Decisions for the solution team", "",
            "- Which trust boundary does each control sit on, and who operates it?",
            "- Which open item is accepted rather than fixed, and who signs that acceptance?"]
    return "\n".join(out) + "\n"


def pentest_scope(app_id: str) -> dict:
    app = BY_APP[app_id]
    rows = [r for r in threat_model(app) if not r["covered"] or r["inherent_rating"] in ("Critical", "High")]
    testable = {"TH-01", "TH-03", "TH-07", "TH-10", "TH-11", "TH-12", "TH-02", "TH-14"}
    objectives = [f"{r['title']} ({r['owasp']})" for r in rows if r["threat"] in testable]
    return {
        "app": app["name"], "recommended": bool(objectives) and (app["internet"] or DATA_IMPACT[app["data"]] >= 4),
        "targets": ["Production-like staging environment" if app["internet"] else "Internal staging environment (tester needs network access)"],
        "objectives": objectives,
        "out_of_scope": ["Denial-of-service against shared infrastructure", "Social engineering of staff", "Other tenants' data"],
        "notes": "Coordinate dates with the owning team, name an emergency contact, and agree where findings are reported before the test starts.",
    }
