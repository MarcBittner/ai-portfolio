"""Review rules for AI requests. Made up for this demo; not legal advice."""

UNITS = ["Customer care", "Grid operations", "Field services", "Regulatory affairs", "Finance", "HR"]
DATA = {"public": "Public material", "internal": "Internal documents", "customer": "Customer records",
        "employee": "Employee records", "grid": "Grid and control-system data"}
ACTIONS = {"suggest": "Suggests; a person writes", "draft": "Drafts; a person approves", "act": "Acts on its own"}
AFFECTS = {"staff": "Only our own staff", "customers": "Customers", "field": "Grid or field safety"}
REVIEWERS = {"cyber": "Cyber security", "privacy": "Privacy", "regulatory": "Regulatory affairs",
             "safety": "Operations safety", "legal": "Legal and procurement", "change": "Change management"}
EVIDENCE = {"owner": "A named business owner accepts the outcome",
            "cyber": "Security has reviewed where the data goes",
            "privacy": "Data kept to the minimum, with a deletion date",
            "regulatory": "Each output is kept on record and can be exported",
            "safety": "The field procedure says a person decides",
            "legal": "Vendor terms forbid training on our data",
            "change": "Affected staff are told and trained",
            "test": "Tried on past cases, error rate written down"}
LANES = {"not_now": "Not now", "full": "Full review", "light": "Light review", "fast": "Fast track"}


def triage(req: dict) -> dict:
    data, action, affects = set(req["data"]), req["action"], req["affects"]
    high, medium = [], []
    if action == "act" and affects != "staff":
        high.append("It acts on its own where customers or safety are affected.")
    if "grid" in data:
        high.append("It reads grid or control-system data.")
    if affects == "field":
        high.append("A wrong output can affect grid or field safety.")
    if data & {"customer", "employee"}:
        medium.append("It reads records about people.")
    if affects == "customers":
        medium.append("Customers see or feel the result.")
    if action == "act":
        medium.append("No person approves before it acts.")
    if req["vendor"] and data - {"public"}:
        medium.append("Non-public data goes to an outside vendor.")
    tier = "High" if high else "Medium" if medium else "Low"
    if action == "act" and affects != "staff":
        lane = "not_now"
    else:
        lane = {"High": "full", "Medium": "light", "Low": "fast"}[tier]

    who = {}
    if "grid" in data or (req["vendor"] and data - {"public"}):
        who["cyber"] = "grid data" if "grid" in data else "non-public data leaves the company"
    if data & {"customer", "employee"}:
        who["privacy"] = "records about people"
    if affects != "staff" or "grid" in data:
        who["regulatory"] = "a regulator may ask how a result was reached"
    if affects == "field":
        who["safety"] = "field or grid safety"
    if req["vendor"]:
        who["legal"] = "outside vendor"
    if req["hours"] >= 200 or action == "act":
        who["change"] = "changes how many people work"

    need = ["owner", *who] + (["test"] if tier != "Low" else [])
    have = set(req.get("evidence", []))
    value = req["hours"] * {1: 0.3, 2: 0.7, 3: 1.0}[req["readiness"]]
    if lane == "not_now":
        order = "Redesign so a person approves"
    elif value >= 150:
        order = "Do first" if lane != "full" else "Plan now, review early"
    else:
        order = "Quick win" if lane == "fast" else "Later"
    lab = {"suggest": "Checking AI suggestions", "draft": "Reviewing and approving AI drafts",
           "act": "Supervising an AI that acts"}[action]
    return {"tier": tier, "lane": lane, "lane_text": LANES[lane], "why": high + medium or ["No rule raised it."],
            "reviewers": [{"id": k, "name": REVIEWERS[k], "why": v} for k, v in who.items()],
            "evidence": [{"id": k, "text": EVIDENCE[k], "done": k in have} for k in need],
            "missing": [EVIDENCE[k] for k in need if k not in have],
            "reportable": tier == "High" or affects == "customers", "order": order,
            "hours_ready": round(value), "lab": f"{lab} ({req['unit']})"}


def decide(req: dict, decision: str, by: str, reason: str) -> tuple[bool, str]:
    out = triage(req)
    if len(by.strip()) < 2:
        return False, "by: write who is deciding."
    if len(reason.strip()) < 10:
        return False, "reason: write at least 10 characters."
    if decision == "park":
        return True, f"Parked by {by.strip()}: {reason.strip()}"
    if out["lane"] == "not_now":
        return False, "action: it acts on its own where customers or safety are affected. Change that first."
    if out["missing"]:
        return False, "evidence: still open: " + "; ".join(out["missing"]) + "."
    return True, f"Approved by {by.strip()}: {reason.strip()}"


def report(items: list[dict]) -> dict:
    rows = [{**triage(i), "title": i["title"], "unit": i["unit"], "status": i.get("status") or "Waiting"}
            for i in items]
    count = {t: sum(r["tier"] == t for r in rows) for t in ("High", "Medium", "Low")}
    listed = [r for r in rows if r["reportable"]]
    labs = sorted({r["lab"] for r in rows if r["lane"] != "not_now"})
    lines = ["# AI use register: summary", "", "Made-up demo data and review rules.", "",
             f"Requests: {len(rows)}. High {count['High']}, medium {count['Medium']}, low {count['Low']}.",
             "", f"## For the regulatory report ({len(listed)})"]
    for r in listed:
        lines += [f"- {r['title']} ({r['unit']}): {r['tier']} risk, {r['lane_text']}, {r['status']}.",
                  f"  Reviewers: {', '.join(x['name'] for x in r['reviewers']) or 'none'}.",
                  f"  Open evidence: {'; '.join(r['missing']) or 'none'}."]
    lines += ["", "## Not listed"] + [f"- {r['title']}: {r['tier']} risk, {r['status']}."
                                     for r in rows if not r["reportable"]]
    lines += ["", "## Enablement labs to run"] + [f"- {x}" for x in labs]
    return {"counts": count, "listed": len(listed), "text": "\n".join(lines) + "\n"}
