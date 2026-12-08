import math
import re
from datetime import date, timedelta

from triagedesk.data import GUARDRAILS, TODAY

WEIGHTS = {"exploitability": 3, "blast_radius": 2, "data_sensitivity": 2, "audit_linkage": 2, "control_gap": 1}
TIERS = [("Critical", 85, 7), ("High", 60, 30), ("Medium", 35, 90), ("Low", 0, 180)]
ACCEPT_WINDOW_DAYS = 5
VERIFIABLE = ("returns", "verified", "scan", "shows", "no longer", "rejected", "fails", "passes", "attached", "disabled",
              "zero", "clean", "appear", "exists", "removes", "blocks", "reports")
GENERIC = ("fix it", "fix the", "turn on", "patch it", "update it")
RANK = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def dimension_scores(f: dict) -> dict:
    base = {"public": 3, "known": 2, "theoretical": 1}[f["exploit"]]
    if f["exposure"] == "internet":
        base += 1
    elif f["exposure"] == "isolated":
        base -= 1
    return {
        "exploitability": max(0, min(3, base)),
        "blast_radius": {"multi": 3, "single": 1}[f["blast"]],
        "data_sensitivity": {"regulated": 3, "confidential": 2, "internal": 1}[f["data"]],
        "audit_linkage": 3 if f["audit"] else 0,
        "control_gap": {"none": 3, "partial": 1, "strong": 0}[f["compensating"]],
    }


def tier_for(score: int) -> tuple[str, int]:
    for name, floor, sla in TIERS:
        if score >= floor:
            return name, sla
    raise AssertionError


def triage(f: dict, today: date = TODAY) -> dict:
    dims = dimension_scores(f)
    raw = sum(WEIGHTS[k] * v for k, v in dims.items())
    score = round(raw / (3 * sum(WEIGHTS.values())) * 100)
    tier, sla = tier_for(score)
    reported = f.get("reporter_priority") or tier
    delta = RANK[tier] - RANK.get(reported, RANK[tier])
    action = "confirm" if delta == 0 else ("raise" if delta < 0 else "lower")
    return {"dimensions": dims, "weights": WEIGHTS, "score": score, "tier": tier, "reporter_priority": reported,
            "action": action, "sla_days": sla, "due": (today + timedelta(days=sla)).isoformat(),
            "escalate_now": tier == "Critical"}


def _words(s: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", s))


def analysis_gate(i: dict) -> dict:
    checks = []
    rc = (i.get("root_cause") or "").strip()
    checks.append(("root_cause", len(rc) >= 20, "Root cause is stated" if len(rc) >= 20 else "No root cause documented"))
    rem = (i.get("remediation") or "").strip()
    ok = _words(rem) >= 8 and not any(g in rem.lower() for g in GENERIC)
    checks.append(("remediation", ok, "Specific remediation" if ok else "Remediation is generic or too short to act on"))
    imp = [p for p in re.split(r"[;,]", i.get("impacted") or "") if p.strip()]
    ok = len(imp) >= 2
    checks.append(("impacted", ok, "Systems and teams named" if ok else "Name the impacted systems and the teams"))
    acc = (i.get("acceptance") or "").strip()
    ok = _words(acc) >= 8 and any(v in acc.lower() for v in VERIFIABLE)
    checks.append(("acceptance", ok, "Acceptance criteria are verifiable" if ok else "Acceptance criteria cannot be verified as written"))
    missing = [c[0] for c in checks if not c[1]]
    return {"id": i["id"], "ready": not missing, "missing": missing,
            "checks": [{"field": f, "ok": ok, "note": n} for f, ok, n in checks]}


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def priority_of(i: dict) -> str:
    return triage(i)["tier"]


def is_open(i: dict) -> bool:
    return i["status"] != "Closed"


def escalations(issues: list[dict], today: date = TODAY) -> list[dict]:
    out = []
    for i in issues:
        if not is_open(i):
            continue
        tier = priority_of(i)
        due = _d(i.get("due"))
        if due and due < today:
            days = (today - due).days
            if tier == "Critical":
                out.append(_esc(i, tier, "overdue Critical", "ELT Sponsor", f"{days} days past due"))
            else:
                out.append(_esc(i, tier, "overdue", "Assignee's Manager", f"{days} days past due"))
        for old, new, reason in i.get("due_log", []):
            if old != new and not reason.strip():
                out.append(_esc(i, tier, "unlogged slippage", "Trust & Assurance Leadership", f"due moved {old} to {new} with no reason"))
        h = _d(i.get("handoff"))
        if i["status"] == "Handoff-ready" and h and not i.get("accepted") and (today - h).days > ACCEPT_WINDOW_DAYS:
            out.append(_esc(i, tier, "non-acceptance", "Assignee's Manager", f"not accepted {(today - h).days} days after handoff (window {ACCEPT_WINDOW_DAYS})"))
    out.sort(key=lambda e: (["ELT Sponsor", "Trust & Assurance Leadership", "Assignee's Manager"].index(e["to"]), e["id"]))
    return out


def _esc(i, tier, trigger, to, why):
    return {"id": i["id"], "title": i["title"], "tier": tier, "trigger": trigger, "to": to, "why": why}


def _tokens(i: dict) -> set[str]:
    stop = {"on", "the", "a", "of", "in", "to", "for", "and", "with", "an", "is"}
    words = re.findall(r"[a-z0-9]+", i["title"].lower())
    return {w.rstrip("s") for w in words if w not in stop and len(w) > 2}


def hygiene(issues: list[dict]) -> dict:
    live = [i for i in issues if is_open(i)]
    dups = []
    for a in range(len(live)):
        for b in range(a + 1, len(live)):
            ta, tb = _tokens(live[a]), _tokens(live[b])
            sim = len(ta & tb) / max(1, min(len(ta), len(tb)))
            if sim >= 0.6:
                dups.append({"a": live[a]["id"], "b": live[b]["id"], "similarity": round(sim, 2),
                             "shared": sorted(ta & tb)})
    missing = []
    for i in live:
        gaps = [k for k, label in (("assignee", "owner"), ("due", "due date"), ("description", "description")) if not i.get(k)]
        if gaps:
            missing.append({"id": i["id"], "missing": [dict(assignee="owner", due="due date", description="description")[g] for g in gaps]})
    return {"duplicates": dups, "missing_fields": missing}


def guardrail_candidates(issues: list[dict]) -> list[dict]:
    out = []
    for i in issues:
        if not (is_open(i) and i.get("cloud")):
            continue
        text = (i["title"] + " " + i["description"] + " " + i.get("remediation", "")).lower()
        for key, policy in GUARDRAILS:
            if key in text:
                out.append({"id": i["id"], "title": i["title"], "guardrail": policy,
                            "why": "cloud-scoped and the fix is a rule a policy can enforce, so it cannot reappear"})
                break
        else:
            out.append({"id": i["id"], "title": i["title"], "guardrail": None,
                        "why": "cloud-scoped but needs a person: no standard preventive rule matches"})
    return out


def metrics(issues: list[dict], today: date = TODAY) -> dict:
    tiers = [t[0] for t in TIERS]
    opened = dict.fromkeys(tiers, 0)
    closed = dict.fromkeys(tiers, 0)
    overdue = unaccepted = slipped = 0
    for i in issues:
        t = priority_of(i)
        if is_open(i):
            opened[t] += 1
            due = _d(i.get("due"))
            overdue += bool(due and due < today)
            unaccepted += not i.get("accepted")
        else:
            closed[t] += 1
        slipped += any(o != n for o, n, _ in i.get("due_log", []))
    return {"open_by_tier": opened, "closed_by_tier": closed, "open": sum(opened.values()), "closed": sum(closed.values()),
            "overdue": overdue, "not_accepted": unaccepted, "slipped_due_dates": slipped,
            "closed_on_time_pct": _on_time(issues)}


def _on_time(issues):
    done = [i for i in issues if not is_open(i)]
    if not done:
        return 0
    return math.floor(100 * sum(_d(i["closed"]) <= _d(i["due"]) for i in done) / len(done))


NUM = re.compile(r"\d+")


def allowed_numbers(*objs) -> set[str]:
    return set(NUM.findall(str(objs)))


def numbers_ok(text: str, allowed: set[str]) -> tuple[bool, str]:
    bad = sorted({n for n in NUM.findall(text) if n not in allowed})
    return (not bad, f"figures not in the data: {', '.join(bad)}" if bad else "every figure appears in the board data")


def ids_ok(text: str, allowed_ids: set[str]) -> tuple[bool, str]:
    bad = sorted(set(re.findall(r"SEC-\d+", text)) - allowed_ids)
    return (not bad, f"unknown ticket ids: {', '.join(bad)}" if bad else "ticket ids ok")
