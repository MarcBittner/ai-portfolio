import copy
from datetime import date

from .data import SITES, UNIT_PARTS

NEXT = {"autopilot": "4.3", "radio": "2.8", "station": "6.2"}


def _find(rows, key, what):
    for r in rows:
        if r["id"] == key:
            return r
    raise ValueError(f"id: no {what} '{key}' at this site")


def apply(site, change, today):
    op, key = change.get("op"), str(change.get("id", ""))[:40]
    if op == "keep_home":
        _find(site["flows"], key, "data flow")["to"] = "us"
    elif op == "sign":
        _find(site["flows"], key, "data flow")["signed"] = True
    elif op == "update_unit":
        _find(site["units"], key, "unit").update(site["release"])
    elif op == "make_plugin":
        _find(site["modules"], key, "module")["how"] = "plugin"
    elif op == "retest":
        r = _find(site["requirements"], key, "requirement")
        r["tested_on"] = site["release"][r["part"]]
    elif op == "plan_risk":
        owner = str(change.get("owner", "")).strip()[:40]
        if not owner:
            raise ValueError("owner: name who fixes it")
        try:
            due = date.fromisoformat(str(change.get("due", "")))
        except ValueError:
            raise ValueError("due: give a date as YYYY-MM-DD") from None
        if not 0 <= (due - today).days <= 90:
            raise ValueError("due: pick a date from today to 90 days ahead")
        _find(site["risks"], key, "risk").update(owner=owner, due=due.isoformat())
    elif op == "take_release":
        if key not in NEXT:
            raise ValueError("id: autopilot, radio or station")
        site["release"][key] = NEXT[key]
    else:
        raise ValueError(f"op: unknown change '{str(op)[:20]}'")


def check(site_id, changes=(), today=None):
    if site_id not in SITES:
        raise ValueError("site: coast or onprem")
    today = today or date.today()
    site = copy.deepcopy(SITES[site_id])
    for c in changes:
        apply(site, c, today)
    blocks, warnings = [], []

    def add(to, area, text, why, op, key, button):
        to.append({"area": area, "text": text, "why": why, "fix": {"op": op, "id": key}, "button": button})

    for f in site["flows"]:
        if f["data"] == "us-technical" and f["to"] != "us":
            add(blocks, "Data boundary", f"{f['name']} sends US technical data to the global platform.", "Export-controlled data needs a licence or must stay.", "keep_home", f["id"], "Keep it on US systems")
        if f["data"] == "software" and not f["signed"]:
            add(blocks, "Data boundary", f"{f['name']} cross into the US unsigned.", "The site cannot tell what it installs.", "sign", f["id"], "Require a signature")
    for u in site["units"]:
        behind = [f"{UNIT_PARTS[p]} {u[p]} (release has {v})" for p, v in site["release"].items() if u[p] != v]
        if behind:
            add(blocks, "Version control", f"{u['id']} does not match the release: {', '.join(behind)}.", "What was tested is not what would go out.", "update_unit", u["id"], f"Update {u['id']}")
    for r in site["requirements"]:
        now = site["release"][r["part"]]
        if r["tested_on"] != now:
            add(blocks, "Evidence", f"{r['id']} {r['text']}: {r['proof'].lower()} is for {UNIT_PARTS[r['part']].lower()} {r['tested_on']}, not {now}.", "The proof is for an older version.", "retest", r["id"], "Record a new test (simulated)")
    for r in site["risks"]:
        if r["level"] in ("high", "critical") and not r.get("owner"):
            add(blocks, "Security risk", f"{r['id']} ({r['level']}): {r['text']}.", "No approved plan: it needs an owner and a date.", "plan_risk", r["id"], "Approve the plan")
    for m in site["modules"]:
        if m["how"] == "copy":
            add(warnings, "Shared platform", f"{m['name']} is a separate copy of shared code.", "Every global fix then has to be made twice.", "make_plugin", m["id"], "Turn it into a plugin")

    shared = sum(m["how"] != "copy" for m in site["modules"])
    planned = [f"{r['id']} stays open: {r['text']}. {r['owner']} fixes it by {r['due']}." for r in site["risks"] if r.get("owner")]
    verdict = "Not ready" if blocks else "Ready with conditions" if warnings or planned else "Ready"
    start = SITES[site_id]
    ask = [f"{m['name']}: offer a plugin point for '{m['needs']}' in the shared platform." for m in start["modules"] if m["how"] == "copy"]
    ask += [f"{f['name']}: make it work without sending US technical data out." for f in start["flows"] if f["data"] == "us-technical"]
    return {
        "verdict": verdict,
        "blocks": blocks,
        "warnings": warnings,
        "planned": planned,
        "shared": {"ok": shared, "of": len(site["modules"])},
        "site": site,
        "next": NEXT,
        "for_global": ask,
        "record": record(site, verdict, blocks, [w["text"] for w in warnings] + planned, today),
    }


def record(site, verdict, blocks, conditions, today):
    lines = [f"Release record, {today.isoformat()}", site["name"], f"Decision: {verdict}", ""]
    lines.append("Release: " + ", ".join(f"{UNIT_PARTS[p]} {v}" for p, v in site["release"].items()))
    for title, rows in (("Open blockers", [b["text"] for b in blocks]), ("Conditions", conditions)):
        lines += ["", f"{title}: {len(rows)}"] + [f"- {t}" for t in rows]
    lines += ["", "Requirements and proof:"] + [f"- {r['id']} {r['text']}: {r['proof']} on {r['tested_on']}" for r in site["requirements"]]
    lines += ["", "Risks:"] + [f"- {r['id']} {r['level']}: {r['text']}" + (f" (owner {r['owner']}, due {r['due']})" if r.get("owner") else " (no plan)") for r in site["risks"]]
    return "\n".join(lines)
