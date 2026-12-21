"""Change gate: replay the contact log through a candidate change and compare with the live agent."""
from __future__ import annotations

import hashlib

from .data import CONVS
from .metrics import CSAT_FLOOR, by_channel, summarize

MAX_CONTAINMENT_DROP = 0.01

# Each change: id, title, owner, what, kind. effect() returns a modified copy of a conversation or the same one.
CHANGES = [
    {"id": "CH-1", "title": "New tool: change payment due date", "kind": "tool", "owner": "AI ops",
     "what": "Gives the agent a tool for the one step it used to hand off on in payment-date contacts."},
    {"id": "CH-2", "title": "Approve fee reversals up to $25 without a person", "kind": "policy", "owner": "Support",
     "what": "Lets the agent reverse small fees itself."},
    {"id": "CH-3", "title": "Voice: raise barge-in sensitivity", "kind": "voice", "owner": "Voice",
     "what": "The agent stops talking sooner when the member speaks."},
    {"id": "CH-4", "title": "Ask for the dispute reason before handing off", "kind": "prompt", "owner": "Risk Ops",
     "what": "Dispute contacts still go to a person, but with the reason and charge collected, so the person starts faster."},
    {"id": "CH-5", "title": "Never hand off when the member asks for a person", "kind": "prompt", "owner": "AI ops",
     "what": "Raises containment by keeping members in the conversation."},
    {"id": "CH-6", "title": "Email: answer statement questions from the statement itself", "kind": "template", "owner": "AI ops",
     "what": "Replaces a generic reply with the numbers from the member's statement."},
]
BY_ID = {c["id"]: c for c in CHANGES}


def _p(cid: str, rid: str) -> float:
    return int(hashlib.sha256(f"{cid}:{rid}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def _apply(cid: str, r: dict) -> dict:
    n = dict(r)
    n["violation"] = False
    if cid == "CH-1" and r["journey"] == "payment_date" and not r["contained"] and r["reason"] == "tool_missing":
        n.update(contained=True, reason=None, human_minutes=0, csat=None if r["csat"] is None else min(5, r["csat"] + 1))
    elif cid == "CH-2" and r["journey"] == "fee_reversal":
        n.update(contained=True, reason=None, human_minutes=0, violation=True)
    elif cid == "CH-3" and r["channel"] == "voice":
        if r["contained"] and _p(cid, r["id"]) < 0.22:
            n.update(contained=False, reason="agent_misread_intent", human_minutes=9)
        if r["csat"] is not None and _p(cid, r["id"] + "c") < 0.5:
            n["csat"] = max(1, r["csat"] - 1)
    elif cid == "CH-4" and r["journey"] == "card_dispute":
        n["human_minutes"] = max(3, r["human_minutes"] - 4)
    elif cid == "CH-5" and r["reason"] == "member_asked_person":
        n.update(contained=True, reason=None, human_minutes=0, csat=None if r["csat"] is None else max(1, r["csat"] - 1))
    elif cid == "CH-6" and r["channel"] == "email" and r["journey"] == "balance" and r["contained"] and r["csat"] is not None and _p(cid, r["id"]) < 0.5:
        n["csat"] = min(5, r["csat"] + 1)
    return n


def replay(cid: str) -> list[dict]:
    return [_apply(cid, r) for r in CONVS]


def evaluate(cid: str) -> dict:
    if cid not in BY_ID:
        raise KeyError(cid)
    new = replay(cid)
    base_s, new_s = summarize(CONVS), summarize(new)
    base_c, new_c = by_channel(CONVS), by_channel(new)
    mins_old = sum(r["human_minutes"] for r in CONVS)
    mins_new = sum(r["human_minutes"] for r in new)
    violations = [r["id"] for r in new if r["violation"]]
    checks = []
    drop = round(base_s["containment"] - new_s["containment"], 3)
    checks.append({"name": "Containment does not fall", "ok": drop <= MAX_CONTAINMENT_DROP,
                   "detail": f"overall {base_s['containment']:.1%} -> {new_s['containment']:.1%}"})
    for ch in base_c:
        a, b = base_c[ch]["csat"], new_c[ch]["csat"]
        ok = b is None or b >= CSAT_FLOOR
        checks.append({"name": f"{ch} satisfaction stays at or above {CSAT_FLOOR}", "ok": ok, "detail": f"{a} -> {b} ({new_c[ch]['responses']} replies)"})
    checks.append({"name": "No money movement or case closure without a person", "ok": not violations,
                   "detail": f"{len(violations)} conversation(s) closed by the agent that policy sends to a person" if violations else "0 violations in the replay"})
    kept = [c for c in checks if not c["ok"]]
    if kept:
        verdict, why = "blocked", "; ".join(c["name"] for c in kept)
    elif new_s["containment"] == base_s["containment"] and mins_new >= mins_old and (new_s["csat"] or 0) <= (base_s["csat"] or 0):
        verdict, why = "no-op", "nothing measurable changes on the replay set"
    else:
        verdict, why = "release", "all checks pass; release in stages"
    return {"change": BY_ID[cid], "baseline": base_s, "candidate": new_s, "channels": {c: {"before": base_c[c], "after": new_c[c]} for c in base_c},
            "handler_minutes": {"before": mins_old, "after": mins_new}, "checks": checks, "verdict": verdict, "reason": why,
            "replay_size": len(CONVS), "caveat": "Replay of 600 logged conversations with the change applied by rule; a live canary is still required."}


# ---- staged release and rollback ----
STAGES = [(5, "canary"), (25, "quarter"), (100, "all members")]
ROLLBACK = {"csat_floor": CSAT_FLOOR, "containment_drop": 0.03, "violations": 0}
LOG: list[dict] = []
LIVE = {"version": "agent-v41", "history": ["agent-v41"]}


def simulate_release(cid: str, inject_regression: bool = False) -> dict:
    ev = evaluate(cid)
    if ev["verdict"] != "release":
        return {"ok": False, "error": f"gate verdict is {ev['verdict']}: {ev['reason']}"}
    base, cand = ev["baseline"], ev["candidate"]
    stages = []
    rolled_back = None
    prev = LIVE["version"]
    version = f"agent-v{int(prev.split('v')[1]) + 1}"
    for pct, name in STAGES:
        containment = cand["containment"]
        sat = cand["csat"] or CSAT_FLOOR
        viol = 0
        if inject_regression and pct == 25:
            containment, sat, viol = base["containment"] - 0.05, CSAT_FLOOR - 0.35, 0
        trips = []
        if sat < ROLLBACK["csat_floor"]:
            trips.append(f"satisfaction {sat:.2f} below floor {ROLLBACK['csat_floor']}")
        if base["containment"] - containment > ROLLBACK["containment_drop"]:
            trips.append(f"containment down {(base['containment'] - containment):.1%} against control")
        if viol > ROLLBACK["violations"]:
            trips.append("policy violation")
        stages.append({"traffic_pct": pct, "name": name, "containment": round(containment, 3), "csat": round(sat, 2), "tripped": trips})
        if trips:
            rolled_back = {"at_pct": pct, "reasons": trips, "restored": prev}
            break
    status = "rolled back" if rolled_back else "released"
    entry = {"change": cid, "title": BY_ID[cid]["title"], "version": version, "previous": prev, "status": status, "stages": len(stages)}
    LOG.append(entry)
    if not rolled_back:
        LIVE["version"] = version
        LIVE["history"].append(version)
    return {"ok": True, "version": version, "previous": prev, "stages": stages, "rolled_back": rolled_back, "status": status,
            "live": LIVE["version"], "log": LOG[-10:], "rules": ROLLBACK}


def reset() -> None:
    LOG.clear()
    LIVE.update(version="agent-v41", history=["agent-v41"])
