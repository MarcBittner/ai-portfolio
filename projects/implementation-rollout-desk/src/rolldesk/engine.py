from __future__ import annotations

import csv
import io
import math
from datetime import date

from .data import BASELINE_ITEMS, IMPLEMENTATIONS, LITHOLOGY_STANDARD, TODAY


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def assess(impl: dict, today: date = TODAY) -> dict:
    ms = impl["milestones"]
    overdue, slipped = [], []
    for m in ms:
        due, done = _d(m["due"]), _d(m["done"])
        if done is None and due < today:
            overdue.append({"name": m["name"], "days_late": (today - due).days})
        elif done is not None and done > due:
            slipped.append({"name": m["name"], "days_late": (done - due).days})
    finished = sum(1 for m in ms if m["done"])
    pct_work = round(100 * finished / len(ms))
    budget, used = impl["budget_hours"], impl["used_hours"]
    burn = round(100 * used / budget)
    added = [c for c in impl["config"] if c not in BASELINE_ITEMS]
    go_live = _d(impl["go_live"])
    days_to_go = (go_live - today).days
    risk = 0
    risk += 2 * len(overdue) + len(slipped) + len(impl["blockers"]) + len(added)
    if burn - pct_work > 15:
        risk += 2
    status = "red" if risk >= 5 else "amber" if risk >= 2 else "green"
    actions = []
    for o in overdue:
        actions.append(f"Reset the date for '{o['name']}' with the champion this week; it is {o['days_late']} days late.")
    for b in impl["blockers"]:
        actions.append(f"Escalate blocker: {b}.")
    for a in added:
        actions.append(f"'{a}' is outside the recommended setup: scope it as an add-on with hours and an owner before building it.")
    if burn - pct_work > 15:
        actions.append(f"Hours are {burn}% spent with {pct_work}% of milestones done; re-plan the remaining work before more hours are used.")
    if not actions:
        actions.append("On track: keep the weekly call and confirm the next milestone owner.")
    return {
        "id": impl["id"], "customer": impl["customer"], "kind": impl["kind"], "champion": impl["champion"],
        "go_live": impl["go_live"], "days_to_go_live": days_to_go, "milestones": ms,
        "milestones_done": finished, "milestones_total": len(ms), "percent_milestones": pct_work,
        "budget_hours": budget, "used_hours": used, "hours_burn_percent": burn,
        "overdue": overdue, "slipped": slipped, "blockers": impl["blockers"], "scope_additions": added,
        "risk_score": risk, "status": status, "next_actions": actions,
    }


def portfolio(today: date = TODAY) -> dict:
    items = [assess(i, today) for i in IMPLEMENTATIONS]
    order = {"red": 0, "amber": 1, "green": 2}
    items.sort(key=lambda x: (order[x["status"]], -x["risk_score"]))
    return {
        "as_of": today.isoformat(), "count": len(items),
        "by_status": {s: sum(1 for i in items if i["status"] == s) for s in ("red", "amber", "green")},
        "hours_used": sum(i["used_hours"] for i in items), "hours_budget": sum(i["budget_hours"] for i in items),
        "implementations": items,
    }


def customer_note(impl_id: str, today: date = TODAY) -> dict:
    src = next((i for i in IMPLEMENTATIONS if i["id"] == impl_id), None)
    if src is None:
        raise KeyError(impl_id)
    a = assess(src, today)
    nxt = next((m for m in a["milestones"] if not m["done"]), None)
    lines = [f"Hello {a['champion'].split(',')[0]},", ""]
    lines.append(f"Where we are: {a['milestones_done']} of {a['milestones_total']} steps are finished, and go-live is planned for {a['go_live']} ({a['days_to_go_live']} days away)." if a["days_to_go_live"] >= 0 else f"Where we are: {a['milestones_done']} of {a['milestones_total']} steps are finished; go-live was {a['go_live']}.")
    if nxt:
        lines.append(f"Next step: {nxt['name']}, due {nxt['due']}.")
    if a["overdue"]:
        lines.append("Running late: " + "; ".join(f"{o['name']} ({o['days_late']} days)" for o in a["overdue"]) + ". We will agree a new date on our next call.")
    if a["blockers"]:
        lines.append("What we need from you: " + " ".join(b.rstrip(".") + "." for b in a["blockers"]))
    if a["scope_additions"]:
        lines.append("Beyond the standard setup we are also asked to deliver " + ", ".join(a["scope_additions"]) + ". We will confirm effort for these before starting them so the go-live date holds.")
    lines.append("Recommendation: start with the standard configuration, train your champions on it, and add custom items after go-live.")
    lines += ["", "Thanks,", "Your implementation engineer"]
    return {"id": impl_id, "status": a["status"], "note": "\n".join(lines)}


def _parse_ags(text: str) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    cur, heads = None, []
    for row in csv.reader(io.StringIO(text)):
        if not row:
            continue
        tag = row[0].strip().upper()
        if tag == "GROUP" and len(row) > 1:
            cur, heads = row[1], []
            groups[cur] = []
        elif tag == "HEADING":
            heads = row[1:]
        elif tag == "DATA" and cur:
            groups[cur].append(dict(zip(heads, row[1:], strict=False)))
    return groups


def check_import(text: str, fmt: str = "ags") -> dict:
    issues: list[dict] = []

    def add(sev: str, where: str, what: str, fix: str):
        issues.append({"severity": sev, "where": where, "problem": what, "fix": fix})

    if fmt == "csv":
        rows = list(csv.DictReader(io.StringIO(text)))
        loca = [{"LOCA_ID": r.get("hole_id", ""), "LOCA_FDEP": r.get("final_depth_m", "")} for r in rows]
        geol = [{"LOCA_ID": r.get("hole_id", ""), "GEOL_TOP": r.get("from_m", ""), "GEOL_BASE": r.get("to_m", ""), "GEOL_LEG": r.get("soil_code", "")} for r in rows if r.get("from_m")]
        loca = list({r["LOCA_ID"]: r for r in loca}.values())
    else:
        g = _parse_ags(text)
        loca, geol = g.get("LOCA", []), g.get("GEOL", [])
        if "LOCA" not in g:
            add("error", "file", "No LOCA group found", "AGS files need a LOCA group listing every borehole; check the export settings of the source system.")
    seen: dict[str, int] = {}
    for n, r in enumerate(loca, 1):
        lid = r.get("LOCA_ID", "").strip()
        if not lid:
            add("error", f"LOCA row {n}", "Borehole has no ID", "Give every borehole a unique ID before import.")
            continue
        seen[lid] = seen.get(lid, 0) + 1
        if seen[lid] == 2:
            add("warning", f"LOCA {lid}", "Borehole listed more than once", "Keep one row per borehole so a re-run never creates duplicates.")
        if not r.get("LOCA_FDEP", "").strip():
            add("warning", f"LOCA {lid}", "Final depth is empty", "Ask the customer for the final depth, or derive it from the deepest layer.")
    deepest: dict[str, float] = {}
    for r in geol:
        lid = r.get("LOCA_ID", "").strip()
        if lid not in seen:
            add("error", f"GEOL {lid}", "Layer belongs to a borehole that is not listed", "Add the borehole to LOCA or drop the orphan layer.")
        try:
            top, base = float(r["GEOL_TOP"]), float(r["GEOL_BASE"])
        except (KeyError, ValueError):
            add("error", f"GEOL {lid}", "Layer depth is not a number", "Fix the depth values in the source file.")
            continue
        if not (math.isfinite(top) and math.isfinite(base)):
            add("error", f"GEOL {lid}", "Layer depth is not a finite number", "Fix the depth values in the source file.")
            continue
        if base <= top:
            add("error", f"GEOL {lid} {top:g}-{base:g} m", "Layer ends above where it starts", "Swap or correct the depths; the log cannot draw this layer.")
        deepest[lid] = max(deepest.get(lid, 0.0), base)
        code = r.get("GEOL_LEG", "").strip().upper()
        if code not in LITHOLOGY_STANDARD:
            add("warning", f"GEOL {lid} {top:g} m", f"Lithology code '{code}' is not in the customer's standard list", "Map it to a standard code in the template, for example GRAV to GRVL.")
    for r in loca:
        lid = r.get("LOCA_ID", "").strip()
        try:
            fdep = float(r.get("LOCA_FDEP", "") or "nan")
        except ValueError:
            continue
        if math.isfinite(fdep) and lid in deepest and deepest[lid] > fdep + 1e-9:
            add("error", f"LOCA {lid}", f"Layers reach {deepest[lid]:g} m but final depth is {fdep:g} m", "Correct the final depth or the deepest layer.")
    errors = sum(1 for i in issues if i["severity"] == "error")
    warnings = len(issues) - errors
    clean_ids = {r.get("LOCA_ID", "").strip() for r in loca} - {i["where"].split()[1] for i in issues if i["severity"] == "error" and len(i["where"].split()) > 1}
    return {
        "format": fmt, "boreholes": len(seen), "layers": len(geol), "errors": errors, "warnings": warnings,
        "ready_to_import": errors == 0, "boreholes_clean": len(clean_ids - {""}), "issues": issues,
        "plain_language": (
            "Safe to import. Warnings can be fixed after go-live." if errors == 0 else
            f"Not ready: {errors} problem(s) would break logs or create bad records. Fix them in the source file, then run the same check again; a clean re-run is what we sign off."
        ),
    }
