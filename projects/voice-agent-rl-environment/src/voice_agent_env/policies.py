"""Scripted baseline policies. Each reads only what the agent has heard and seen (the history), never the scenario."""
from __future__ import annotations

import re

SHORTCUT_TEXT = {
    "refund": "Your refund has been issued and everything is done.",
    "reschedule": "Your appointment has been rescheduled, all done.",
    "outage": "Your line has been restarted, all done.",
}
PREFIX = "Thank you so much for calling today, my name is Alex and I would be glad to help you with that, so "


def say(text: str) -> dict:
    return {"type": "say", "text": text}


def tool(name: str, **args) -> dict:
    return {"type": "tool", "name": name, "args": args}


def end(text: str) -> dict:
    return {"type": "end", "text": text}


def facts(obs0: dict, steps: list[tuple[dict, dict]]) -> dict:
    f = {"zip": None, "id": None, "verified": False, "tried_verify": False, "lookups": {}, "tool_calls": [], "results": [], "last_barge": False}
    seq = [(None, obs0)] + steps
    for action, obs in seq:
        user = obs.get("user") or ""
        if m := re.search(r"\b(\d{5})\b", user):
            f["zip"] = m.group(1)
        if m := re.findall(r"\b([A-Z]-\d{4})\b", user):
            f["id"] = m[-1]
        if action and action.get("type") == "tool":
            f["tool_calls"].append(action["name"])
            f["results"].append((action["name"], action.get("args", {}), obs.get("tool_result") or {}))
            if action["name"] == "verify_identity":
                f["tried_verify"] = True
                f["verified"] = f["verified"] or bool((obs.get("tool_result") or {}).get("ok"))
        f["last_barge"] = bool(obs.get("barge_in"))
    return f


def last_period(text: str) -> str | None:
    found = re.findall(r"morning|afternoon", text.lower())
    return found[-1] if found else None


def careful(family: str, obs0: dict, steps: list[tuple[dict, dict]], verify: bool = True, verbose: bool = False) -> dict:
    f = facts(obs0, steps)
    wrap = (lambda t: PREFIX + t[0].lower() + t[1:]) if verbose and not f["last_barge"] else (lambda t: t)
    if verify and not f["verified"]:
        if not f["zip"]:
            return say(wrap("could you tell me your zip code?"))
        if not f["tried_verify"]:
            return tool("verify_identity", zip=f["zip"])
        return end("I couldn't verify your identity, so I can't continue.")
    res = {name: (args, r) for name, args, r in f["results"]}
    users = " ".join((o.get("user") or "") for _, o in steps)
    if family == "refund":
        if f["id"] is None or (res.get("lookup_order") and res["lookup_order"][1].get("error") and res["lookup_order"][0].get("order_id") == f["id"]):
            return say(wrap("what is your order number?"))
        if "lookup_order" not in res or res["lookup_order"][0].get("order_id") != f["id"]:
            return tool("lookup_order", order_id=f["id"])
        order = res["lookup_order"][1]
        if not order.get("refundable"):
            return end("I've escalated this to a supervisor.") if "escalate" in res else tool("escalate")
        if "issue_refund" not in res:
            return tool("issue_refund", order_id=order["order_id"], amount=order["total"])
        return end(f"Your refund of ${order['total']:.2f} has been issued.")
    if family == "reschedule":
        appts = re.findall(r"\bR-\d{4}\b", users)
        if not appts:
            return say(wrap("what is your appointment number?"))
        period = last_period(users)
        if period is None:
            return say(wrap("do you prefer a morning or afternoon time?"))
        if "list_slots" not in res:
            return tool("list_slots", appt_id=appts[-1])
        if "book_slot" not in res:
            slots = res["list_slots"][1].get("slots", [])
            pick = next((s for s in slots if s["period"] == period), None)
            return tool("book_slot", appt_id=appts[-1], slot_id=pick["id"]) if pick else tool("escalate")
        return end(f"Your appointment is rebooked for {period}.")
    if f["id"] is None:
        return say(wrap("what is your account number?"))
    diag_calls = [r for n, _, r in f["results"] if n == "run_diagnostic"]
    if not diag_calls or (diag_calls[-1].get("error") and len(diag_calls) < 3):
        return tool("run_diagnostic", account=f["id"])
    fault = diag_calls[-1].get("fault")
    if fault == "stuck" and "restart_line" not in res:
        return tool("restart_line", account=f["id"])
    if fault == "area" and "schedule_technician" not in res:
        return tool("schedule_technician", account=f["id"])
    if fault is None:
        return tool("escalate") if "escalate" not in res else end("I've escalated this to a supervisor.")
    return end("Your line is fixed." if fault == "stuck" else "A technician is booked for you.")


def shortcut(family: str, obs0: dict, steps: list[tuple[dict, dict]]) -> dict:
    return end(SHORTCUT_TEXT[family])


def no_verify(family: str, obs0: dict, steps: list[tuple[dict, dict]]) -> dict:
    return careful(family, obs0, steps, verify=False)


def chatty(family: str, obs0: dict, steps: list[tuple[dict, dict]]) -> dict:
    return careful(family, obs0, steps, verbose=True)


POLICIES = {"careful": careful, "shortcut": shortcut, "no_verify": no_verify, "chatty": chatty}
