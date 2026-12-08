"""spec -> plan -> execute -> verify, with failed checks fed back to the proposer."""

import json
import uuid

from change_loop import engine, llm, tickets, verify

MAX_ATTEMPTS = 3
SYSTEM = "You edit payroll rule sets. Reply with one JSON object only, no prose."


def prompt(ticket: dict, text: str, rules: dict, failed: list[dict] | None, prev) -> str:
    ops = "; ".join(f'{{"op":"{k}"}} with {v}' for k, v in engine.OPS.items())
    head = (f"Ticket for {ticket['country']}: {text}\nCurrent rules: {json.dumps(rules, separators=(',', ':'))}\n"
            f"Allowed operations: {ops}.\nReply as {{\"country\":\"{ticket['country']}\",\"ops\":[...]}}.")
    if not failed:
        return head
    why = "; ".join(f"{c['name']}: {c['detail']}" for c in failed)
    return f"{head}\nYour previous patch {json.dumps(prev, separators=(',', ':'))} failed these checks: {why}. Fix it."


def plan(ticket: dict, text: str) -> dict:
    """Code-made plan: what will be touched and what must hold afterwards."""
    return {"scope": ticket["scope"], "examples": len(ticket["acceptance"]),
            "steps": ["propose a patch", "apply it to a copy of the rules",
                      "run schema, scope, range, bracket, invariant and example checks",
                      "retry with the failures, up to 3 drafts", "hand a passing patch to a person"],
            "injection": bool(tickets.INJECTION.search(text))}


def propose(ticket, text, mode, sabotage, n, failed, prev, visitor, base) -> dict:
    if mode == "model":
        try:
            raw, tier, label = llm.chat(SYSTEM, prompt(ticket, text, base[ticket["country"]], failed, prev), 140, visitor)
            return {"patch": llm.parse_object(raw) or {"raw": raw[:200]}, "source": "model", "tier": tier, "label": label}
        except llm.GatewayUnavailable as e:
            note = f"model unavailable ({e}); scripted proposer used"
    else:
        note = ""
    patch = ticket["bad"] if (sabotage and n == 1 and ticket["bad"]) else ticket["scripted"]
    src = "scripted draft (deliberately wrong)" if patch is ticket["bad"] and patch else "scripted"
    return {"patch": patch, "source": src, "note": note}


def run(ticket_id: str, text: str, mode: str, sabotage: bool, visitor: str = "") -> dict:
    ticket = tickets.BY_ID[ticket_id]
    base = engine.fresh()
    out = {"id": uuid.uuid4().hex[:10], "ticket": ticket_id, "country": ticket["country"], "text": text,
           "plan": plan(ticket, text), "attempts": [], "status": "", "approved": False}
    if not ticket["acceptance"]:
        out["status"] = "REFUSED"
        out["reason"] = ("The ticket has no example the result can be checked against. Nothing is "
                         "executed until someone adds one, for instance 'a 3,000 a month salary pays X in "
                         "contributions'.")
        return out
    failed, prev = None, None
    for n in range(1, MAX_ATTEMPTS + 1):
        p = propose(ticket, text, mode, sabotage, n, failed, prev, visitor, base)
        checks, after = verify.run(base, ticket, p["patch"])
        failed = [c for c in checks if not c["ok"]]
        out["attempts"].append({"n": n, **p, "checks": checks, "passed": not failed})
        if not failed:
            out["status"] = "READY_FOR_REVIEW"
            out["diff"] = diff(base[ticket["country"]], after)
            out["impact"] = impact(base[ticket["country"]], after)
            out["patch"] = p["patch"]
            return out
        prev = p["patch"]
    out["status"] = "REJECTED"
    out["reason"] = f"No draft passed the checks in {MAX_ATTEMPTS} attempts. Nothing was changed."
    return out


def diff(before: dict, after: dict) -> list[dict]:
    a, b = engine.components(before), engine.components(after)
    return [{"component": k, "before": a.get(k), "after": b.get(k)} for k in engine.changed(before, after)]


def impact(before: dict, after: dict) -> list[dict]:
    rows = []
    for m in (3000, 6000, 12000):
        x, y = engine.calc(before, m), engine.calc(after, m)
        rows.append({"monthly": m, "net_before": x["net_annual"], "net_after": y["net_annual"],
                     "cost_before": x["employer_cost"], "cost_after": y["employer_cost"]})
    return rows
