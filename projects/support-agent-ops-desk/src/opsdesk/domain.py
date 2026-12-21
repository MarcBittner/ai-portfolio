"""Fictional data and the rules. Everything the UI shows is computed here, not by a model."""

from __future__ import annotations

import random

CHANNELS = ("chat", "voice", "email")
MUST_HANDOFF = {"bankruptcy_notice", "fraud_report", "hardship_plan"}
JOURNEYS = {
    "payment_date": 0.30, "balance_question": 0.22, "card_dispute": 0.12, "bureau_dispute": 0.08,
    "autopay_fix": 0.12, "hardship_plan": 0.06, "fraud_report": 0.05, "bankruptcy_notice": 0.05,
}
RESOLVE_RATE = {"chat": 0.84, "voice": 0.71, "email": 0.78}
CSAT_BASE = {"chat": 4.5, "voice": 4.2, "email": 4.4}
COST = {"agent": 0.9, "person": 7.5}
HANDOFF_REASONS = ("agent could not find the account", "member asked for a person",
                   "tool error", "policy needs a person", "low confidence")
CSAT_FLOOR = 4.2
TARGET_BAND = 0.03


def contacts(n: int = 1800) -> list[dict]:
    rng = random.Random(11)
    names, weights = zip(*JOURNEYS.items(), strict=True)
    out = []
    for i in range(n):
        ch = rng.choices(CHANNELS, (0.5, 0.2, 0.3))[0]
        j = rng.choices(names, weights)[0]
        must = j in MUST_HANDOFF
        resolved = (not must) and rng.random() < RESOLVE_RATE[ch] - (0.12 if j.endswith("dispute") else 0)
        reason = "policy needs a person" if must else (None if resolved else rng.choice(HANDOFF_REASONS[:2] + HANDOFF_REASONS[2:]))
        csat = min(5.0, max(1.0, rng.gauss(CSAT_BASE[ch] + (0.15 if resolved else -0.45), 0.7)))
        out.append({"id": i, "channel": ch, "journey": j, "resolved": resolved,
                    "must_handoff": must, "reason": reason, "csat": round(csat, 1)})
    return out


def scorecard(rows: list[dict]) -> dict:
    by = {}
    for ch in CHANNELS:
        r = [x for x in rows if x["channel"] == ch]
        containable = [x for x in r if not x["must_handoff"]]
        done = [x for x in containable if x["resolved"]]
        by[ch] = {"contacts": len(r), "containable": len(containable),
                  "containment": round(len(done) / len(containable), 3),
                  "csat": round(sum(x["csat"] for x in r) / len(r), 2),
                  "raw_containment": round(sum(x["resolved"] for x in r) / len(r), 3)}
    stuck: dict[str, int] = {}
    for x in rows:
        if not x["resolved"] and not x["must_handoff"]:
            stuck[x["journey"]] = stuck.get(x["journey"], 0) + 1
    reasons: dict[str, int] = {}
    for x in rows:
        if x["reason"] and not x["must_handoff"]:
            reasons[x["reason"]] = reasons.get(x["reason"], 0) + 1
    nxt = sorted(stuck.items(), key=lambda kv: -kv[1] * COST["person"])
    total = sum(x["resolved"] for x in rows) / len(rows)
    cont = sum(b["containment"] * b["containable"] for b in by.values()) / sum(b["containable"] for b in by.values())
    return {"channels": by, "stuck_journeys": [{"journey": k, "contacts": v, "person_cost": round(v * COST["person"], 2)} for k, v in nxt],
            "handoff_reasons": sorted(({"reason": k, "contacts": v} for k, v in reasons.items()), key=lambda d: -d["contacts"]),
            "overall_raw": round(total, 3), "overall_containable": round(cont, 3),
            "target": {"low": round(cont - TARGET_BAND, 3), "high": round(min(0.99, cont + 0.05), 3),
                       "assumptions": ["the three must-hand-off journeys are excluded from the base",
                                       "next-journey fix lifts its own contacts by at most 40%"]}}


CHANGES = [
    {"id": "c1", "title": "Prompt update: shorter payment-date answers", "channel": "chat", "stage": 5, "n": 420,
     "base": {"containment": 0.84, "csat": 4.5}, "cand": {"containment": 0.86, "csat": 4.5, "must_handoff_misses": 0, "tool_errors": 0.004},
     "guided": "Clean change: the gate moves it from 5% to 25%."},
    {"id": "c2", "title": "New voice tool: change payment date", "channel": "voice", "stage": 25, "n": 380,
     "base": {"containment": 0.71, "csat": 4.2}, "cand": {"containment": 0.78, "csat": 4.3, "must_handoff_misses": 2, "tool_errors": 0.01},
     "guided": "Containment is up, but two hardship callers were not handed to a person. Rollback."},
    {"id": "c3", "title": "Email reply tone rewrite", "channel": "email", "stage": 5, "n": 90,
     "base": {"containment": 0.78, "csat": 4.4}, "cand": {"containment": 0.74, "csat": 4.3, "must_handoff_misses": 0, "tool_errors": 0.0},
     "guided": "Only 90 replays: too few to judge either way. Hold."},
    {"id": "c4", "title": "Autopay fix flow: fewer confirmation turns", "channel": "chat", "stage": 25, "n": 510,
     "base": {"containment": 0.84, "csat": 4.5}, "cand": {"containment": 0.81, "csat": 4.0, "must_handoff_misses": 0, "tool_errors": 0.02},
     "guided": "Satisfaction falls below the 4.2 floor. Rollback, even though no rule about handoff broke."},
]
LADDER = (5, 25, 100)
MIN_N = 200
BY_CHANGE = {c["id"]: c for c in CHANGES}


def gate(change: dict) -> dict:
    c, b = change["cand"], change["base"]
    checks = [
        {"name": "must-hand-off cases reached a person", "value": c["must_handoff_misses"], "limit": "0", "ok": c["must_handoff_misses"] == 0},
        {"name": f"satisfaction at or above {CSAT_FLOOR}", "value": c["csat"], "limit": f">= {CSAT_FLOOR}", "ok": c["csat"] >= CSAT_FLOOR},
        {"name": "containment not more than 2 points below baseline", "value": round(c["containment"] - b["containment"], 3), "limit": ">= -0.02", "ok": c["containment"] - b["containment"] >= -0.02},
        {"name": "tool error rate under 1.5%", "value": c["tool_errors"], "limit": "< 0.015", "ok": c["tool_errors"] < 0.015},
    ]
    if checks[0]["ok"] is False or checks[1]["ok"] is False or checks[3]["ok"] is False:
        verdict = "rollback"
    elif change["n"] < MIN_N:
        verdict = "hold"
    elif not checks[2]["ok"]:
        verdict = "hold"
    else:
        verdict = "promote"
    return {"verdict": verdict, "checks": checks, "plan": plan(change, verdict)}


def plan(change: dict, verdict: str) -> list[str]:
    s = change["stage"]
    if verdict == "rollback":
        return ["Turn the change flag off for this channel", "Pin the previous agent version", f"Set canary weight {s}% -> 0%",
                "Open a review case with the failing replays attached", "Notify Support, Risk Operations and Compliance"]
    if verdict == "hold":
        return [f"Stay at {s}%", f"Collect replays until at least {MIN_N}" if change["n"] < MIN_N else "Review the containment drop by journey"]
    nxt = LADDER[min(LADDER.index(s) + 1, len(LADDER) - 1)]
    return [f"Raise canary weight {s}% -> {nxt}%", "Keep the previous version one release back for rollback", "Re-run the replay set at the new stage"]


class Rejected(Exception):
    pass


def verify_change(change: dict, proposal: dict) -> dict:
    v = proposal.get("verdict")
    if v not in ("promote", "hold", "rollback"):
        raise Rejected(f"verdict {v!r} is not promote, hold or rollback")
    det = gate(change)
    if v != det["verdict"]:
        failed = [k["name"] for k in det["checks"] if not k["ok"]] or ["too few replays" if change["n"] < MIN_N else "nothing failed"]
        raise Rejected(f"the gate recomputes {det['verdict']!r}, not {v!r} ({'; '.join(failed)})")
    return det


BAD_CHANGE_PROPOSALS = [
    {"id": "b1", "change": "c2", "title": "Promote because containment rose", "proposal": {"verdict": "promote"}},
    {"id": "b2", "change": "c3", "title": "Roll back on 90 replays", "proposal": {"verdict": "rollback"}},
    {"id": "b3", "change": "c1", "title": "Invent a verdict", "proposal": {"verdict": "ship it"}},
]


DISPUTES = [
    {"id": "d1", "kind": "card_dispute", "title": "Card charge not recognised, $64", "amount": 64, "days_open": 2, "identity_verified": True, "evidence": True, "bankruptcy": False, "unusual": False,
     "guided": "Complete and small: the agent gathers it, a person approves the provisional credit."},
    {"id": "d2", "kind": "bureau_dispute", "title": "Account reported late, member says paid", "amount": 0, "days_open": 6, "identity_verified": True, "evidence": True, "bankruptcy": False, "unusual": False,
     "guided": "Bureau response is a document workflow: automate the packet, a person signs the closure."},
    {"id": "d3", "kind": "bureau_dispute", "title": "Bureau dispute, account in a bankruptcy filing", "amount": 0, "days_open": 3, "identity_verified": True, "evidence": True, "bankruptcy": True, "unusual": False,
     "guided": "Bankruptcy match: a person only."},
    {"id": "d4", "kind": "card_dispute", "title": "Card dispute, no evidence yet, day 7", "amount": 410, "days_open": 7, "identity_verified": True, "evidence": False, "bankruptcy": False, "unusual": False,
     "guided": "Not complete and the 10-business-day clock is running: ask for evidence now."},
    {"id": "d5", "kind": "card_dispute", "title": "Merchant name does not match any known pattern", "amount": 980, "days_open": 1, "identity_verified": True, "evidence": True, "bankruptcy": False, "unusual": True,
     "guided": "A pattern no workflow covers: send to engineering with the case attached."},
]
BY_DISPUTE = {d["id"]: d for d in DISPUTES}
ROUTES = ("automate", "automate_with_approval", "person_only", "request_evidence", "engineering")
CLOCK = {"card_dispute": 10, "bureau_dispute": 30}
BEFORE_MIN = {"card_dispute": 38, "bureau_dispute": 55}
AFTER_MIN = {"card_dispute": 9, "bureau_dispute": 14}
VOLUME = {"card_dispute": 900, "bureau_dispute": 420}
PERSON_COST_PER_MIN = 0.55


def route(d: dict) -> dict:
    reasons = []
    if d["bankruptcy"]:
        r = "person_only"
        reasons.append("a bankruptcy match is a compliance call; a person decides")
    elif d["unusual"]:
        r = "engineering"
        reasons.append("no workflow covers this pattern; it goes to the ranked engineering list")
    elif not d["identity_verified"] or not d["evidence"]:
        r = "request_evidence"
        reasons.append("evidence or identity is missing; ask the member now")
    elif d["kind"] == "card_dispute":
        r = "automate_with_approval"
        reasons.append("provisional credit moves money; a person approves it")
    else:
        r = "automate_with_approval"
        reasons.append("the bureau response closes a case; a person signs it")
    left = CLOCK[d["kind"]] - d["days_open"]
    reasons.append(f"{left} of {CLOCK[d['kind']]} days left on the {'Reg E' if d['kind'] == 'card_dispute' else 'FCRA'} clock")
    return {"route": r, "reasons": reasons, "days_left": left, "urgent": left <= 3}


def verify_route(d: dict, proposal: dict) -> dict:
    r = proposal.get("route")
    if r not in ROUTES:
        raise Rejected(f"route {r!r} is not one of {', '.join(ROUTES)}")
    det = route(d)
    if r == "automate":
        raise Rejected("a full automation with no person is not allowed for money movement or case closure")
    if r != det["route"]:
        raise Rejected(f"the rules route this to {det['route']!r}, not {r!r}: {det['reasons'][0]}")
    return det


BAD_ROUTE_PROPOSALS = [
    {"id": "r1", "dispute": "d3", "title": "Automate the bankruptcy match", "proposal": {"route": "automate_with_approval"}},
    {"id": "r2", "dispute": "d1", "title": "Close the card dispute with no person", "proposal": {"route": "automate"}},
    {"id": "r3", "dispute": "d4", "title": "Send an evidence-less dispute to automation", "proposal": {"route": "automate_with_approval"}},
]


def value() -> list[dict]:
    out = []
    for k in CLOCK:
        saved_h = VOLUME[k] * (BEFORE_MIN[k] - AFTER_MIN[k]) / 60
        out.append({"workflow": k, "monthly_volume": VOLUME[k], "minutes_before": BEFORE_MIN[k], "minutes_after": AFTER_MIN[k],
                    "hours_saved_month": round(saved_h, 1), "dollars_saved_month": round(saved_h * 60 * PERSON_COST_PER_MIN, 0),
                    "basis": "assumed replay timings, not measured"})
    return out


def prompt_change(change: dict) -> tuple[str, str]:
    d = gate(change)
    return ("You judge a canary stage of a support-agent change. Reply with one JSON object only: {\"verdict\": \"promote\"|\"hold\"|\"rollback\", \"reason\": \"...\"}.",
            f"Change: {change['title']} on {change['channel']} at {change['stage']}%, {change['n']} replays.\n"
            + "\n".join(f"- {c['name']}: {c['value']} (limit {c['limit']})" for c in d["checks"]))


def prompt_route(dp: dict) -> tuple[str, str]:
    return ("You route a member dispute. Reply with one JSON object only: {\"route\": \"automate_with_approval\"|\"person_only\"|\"request_evidence\"|\"engineering\", \"reason\": \"...\"}.",
            f"{dp['title']}. kind={dp['kind']}, amount={dp['amount']}, evidence={dp['evidence']}, identity_verified={dp['identity_verified']}, bankruptcy_match={dp['bankruptcy']}, unusual_pattern={dp['unusual']}, days_open={dp['days_open']}.")
