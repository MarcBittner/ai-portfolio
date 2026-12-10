"""Ranking, deadlines, escalation and reporting. Plain rules, so every call can be defended."""
import json
import math
import re

from propvuln.data import CLOSED_LAST_QUARTER, CONTROLS, FINDINGS, SURFACES

SLA_DAYS = {"P1": 3, "P2": 14, "P3": 45, "P4": 90}
WARN_AT = 0.6
EXPLOIT_POINTS = {"active": 40, "public": 25, "none": 0}
DATA_POINTS = {"deal": 20, "personal": 14, "internal": 5, "none": 0}
EXPLOIT_WORDS = {"active": "attackers are using it now", "public": "exploit code is public", "none": "no known exploit"}


def score(f: dict) -> dict:
    parts = {"exploitation": EXPLOIT_POINTS[f["exploit"]], "reachable in our code": 20 if f["reachable"] else 0,
             "open to the internet": 15 if f["internet"] else 0, "data at stake": DATA_POINTS[f["data"]], "severity score": round(f["cvss"] / 2)}
    if not f["reachable"]:
        parts["exploitation"] //= 4
    total = sum(parts.values())
    tier = "P1" if total >= 75 else "P2" if total >= 55 else "P3" if total >= 30 else "P4"
    return {"score": total, "tier": tier, "parts": parts}


def why(f: dict) -> str:
    bits = [EXPLOIT_WORDS[f["exploit"]], "reachable" if f["reachable"] else "not reachable from our code",
            "open to the internet" if f["internet"] else "not open to the internet"]
    if f["data"] in ("deal", "personal"):
        bits.append("touches confidential deal documents" if f["data"] == "deal" else "touches personal data")
    return ", ".join(bits)


def item(f: dict, day: int, claimed: set[str], verified: set[str]) -> dict:
    s = score(f)
    surface, owner = SURFACES[f["surface"]]
    sla = SLA_DAYS[s["tier"]]
    age = f["age"] + day
    left = sla - age
    if f["id"] in verified:
        state, to = "closed", None
    elif left < 0:
        state, to = "overdue", "Head of Security" if s["tier"] in ("P1", "P2") else f"{owner} manager"
    elif age >= sla * WARN_AT:
        state, to = "due soon", f"{owner} lead"
    else:
        state, to = "on track", None
    note = ""
    if f["id"] in claimed and f["id"] not in verified:
        note = "Owner says fixed. Stays open until a rescan confirms it."
    return f | s | {"surface_name": surface, "owner": owner, "sla": sla, "age": age, "left": left, "state": state, "escalate_to": to,
                    "audit_exception": state == "overdue" and s["tier"] in ("P1", "P2"), "why": why(f), "closure_note": note,
                    "soc2": CONTROLS[f["surface"]][0], "iso": CONTROLS[f["surface"]][1]}


def queue(day: int = 0, claimed: set[str] = frozenset(), verified: set[str] = frozenset()) -> list[dict]:
    items = [item(f, day, claimed, verified) for f in FINDINGS]
    return sorted(items, key=lambda i: (i["state"] == "closed", i["tier"], -i["score"], i["left"]))


def metrics(items: list[dict]) -> dict:
    open_ = [i for i in items if i["state"] != "closed"]
    done = [i for i in items if i["state"] == "closed"]
    closed = CLOSED_LAST_QUARTER + [(i["tier"], i["age"], i["age"] <= i["sla"]) for i in done]
    met = sum(ok for _, _, ok in closed) + sum(i["state"] != "overdue" for i in open_)
    mttr = {}
    for t in SLA_DAYS:
        days = [d for tier, d, _ in closed if tier == t]
        mttr[t] = round(math.fsum(days) / len(days), 1) if days else None
    return {"open": len(open_), "exposed_urgent": sum(i["internet"] and i["tier"] in ("P1", "P2") for i in open_),
            "overdue": sum(i["state"] == "overdue" for i in open_), "due_soon": sum(i["state"] == "due soon" for i in open_),
            "audit_exceptions": sum(i["audit_exception"] for i in open_), "sla_met_pct": round(100 * met / (len(closed) + len(open_))), "mttr_days": mttr}


def evidence(items: list[dict]) -> list[dict]:
    """One row per finding for an auditor. Only a rescan counts as proof of a fix."""
    rows = []
    for i in sorted(items, key=lambda x: (x["soc2"], x["id"])):
        if i["state"] == "closed":
            status, proof = "Met" if i["age"] <= i["sla"] else "Closed late", "Rescan confirmed the fix"
        elif i["state"] == "overdue":
            status, proof = "Exception", f"Overdue, escalated to {i['escalate_to']}"
        else:
            status, proof = "Open, in deadline", "Owner claim only, awaiting rescan" if i["closure_note"] else "Tracked with owner and deadline"
        rows.append({"id": i["id"], "soc2": i["soc2"], "iso": i["iso"], "tier": i["tier"], "owner": i["owner"], "opened_days_ago": i["age"],
                     "deadline_days": i["sla"], "status": status, "proof": proof})
    return rows


def facts(i: dict) -> str:
    timing = f"overdue by {-i['left']} days" if i["left"] < 0 else f"{i['left']} days left"
    return (f"Finding: {i['title']} ({i['surface_name']}). Priority {i['tier']}, deadline {i['sla']} days, open {i['age']} days, {timing}. "
            f"Why it matters: {i['why']}. Owner: {i['owner']}. Send to: {i['escalate_to'] or i['owner']}.")


def template_note(i: dict) -> str:
    timing = f"is {-i['left']} days past its {i['sla']}-day deadline" if i["left"] < 0 else f"has {i['left']} days left of its {i['sla']}-day deadline"
    return (f"To {i['escalate_to'] or i['owner']}: \"{i['title']}\" ({i['tier']}) {timing}. It matters because: {i['why']}. "
            f"{i['owner']} owns the fix. Please reply with a fix date; the finding closes when a rescan confirms it.")


def check_note(draft: str, i: dict) -> str | None:
    text = draft.strip()
    if not text:
        return "is empty"
    allowed = set(re.findall(r"\d+", facts(i)))
    extra = sorted(set(re.findall(r"\d+", text)) - allowed)
    if extra:
        return f"states a number that is not in the record ({', '.join(extra)})"
    if re.search(r"\b(has been|is now|was|already) (fixed|resolved|patched|closed|mitigated)\b|\bno action (is )?(needed|required)\b", text, re.I):
        return "says the problem is dealt with while it is still open"
    return None


# ---- disclosure intake ----

LEVELS = {"exploit": ["none", "public", "active"], "reachable": [False, True], "internet": [False, True], "data": ["none", "internal", "personal", "deal"]}


def read_by_rules(text: str) -> dict:
    t = text.lower()
    active = re.search(r"(already|actively|currently) (being )?exploit|in the wild", t)
    public = re.search(r"proof of concept|exploit code|publish", t)
    data = "deal" if re.search(r"deal room|offering memorandum|confidential|contract|financials", t) else "personal" if re.search(r"email|address|account|personal", t) else "internal"
    return {"exploit": "active" if active else "public" if public else "none", "reachable": True,
            "internet": bool(re.search(r"internet|public api|remote", t)) and "office network only" not in t, "data": data}


def parse_model(text: str) -> dict:
    m = re.search(r"\{.*?\}", text, re.S)
    try:
        raw = json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}
    return {k: raw[k] for k, allowed in LEVELS.items() if k in raw and type(raw[k]) is type(allowed[0]) and raw[k] in allowed}


def triage_report(text: str, model: dict, day: int = 0) -> dict:
    """The more serious reading wins, so neither a weak model nor text inside the report can lower a priority."""
    rules = read_by_rules(text)
    merged, differ = {}, []
    for k, allowed in LEVELS.items():
        values = [rules[k]] + ([model[k]] if k in model else [])
        merged[k] = max(values, key=allowed.index)
        if k in model and model[k] != rules[k]:
            differ.append(k)
    surface = "iam" if re.search(r"password|single sign-on|access key|permission", text, re.I) else "dast"
    f = {"id": "NEW", "surface": surface, "title": "Reported by an outside researcher", "cvss": 7.5, "age": 0} | merged
    i = item(f, 0, set(), set())
    rank = 1 + sum((o["tier"], -o["score"]) < (i["tier"], -i["score"]) for o in queue(day) if o["state"] != "closed")
    return {"item": i, "rules": rules, "model": model, "differ": differ, "rank": rank,
            "reply": f"Thank you. We have logged your report as {i['tier']}, assigned it to our {i['owner'].lower()} and aim to fix it within {i['sla']} days."}
