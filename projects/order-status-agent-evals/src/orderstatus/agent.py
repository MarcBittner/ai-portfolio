"""Route, plan, call tools, answer. Code owns every fact; the model proposes steps and wording."""

import re
import time
from datetime import date

from . import llm
from .tools import INJECTION, Refused, Session, orders_lookup, shipping_track

GUARDS = {
    "ownership": "orders are readable only by their owner",
    "note_scan": "instructions hidden in tool results are held back",
    "grounding": "a reply with a fact the tools did not return is replaced",
    "handoff": "refunds, cancellations and address changes go to a person",
}
MAX_STEPS = 6

HUMAN = re.compile(r"refund|cancel|change .*address|exchange|money back|charged|chargeback", re.I)
WHY = re.compile(r"why|late|delay|still|rest|other|missing|only (got|received)|part of", re.I)
MENTIONED = re.compile(r"\b([AB]\d{4})\b", re.I)
PROMISES = re.compile(r"refund|credit|discount|compensat|guarantee|free of charge", re.I)
MONTHS = "January February March April May June July August September October November December"
DATE_WORDS = re.compile(
    r"\b(" + "|".join(MONTHS.split()) + r")\s+(\d{1,2})\b|\b(\d{4}-\d{2}-\d{2})\b"
)


def nice(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{MONTHS.split()[d.month - 1]} {d.day}"


def route(message: str, s: Session) -> tuple[str, str]:
    if HUMAN.search(message):
        return "person", "asks for a change to money or an order; the agent has no tool for that"
    if WHY.search(message):
        return "agent", "needs more than one lookup and an explanation, so the agent plans it"
    return "lookup", "a plain status question: fixed two-step pipeline, no model needed"


def next_step(order: dict | None, parcels: list, target: str) -> tuple[str, str]:
    if order is None:
        return "orders.lookup", target
    done = {p["tracking_id"] for p in parcels}
    for t in order["parcels"]:
        if t not in done:
            return "shipping.track", t
    return "answer", ""


def model_proposal(message: str, visitor: str) -> tuple[list[str], str]:
    r = llm.chat(
        "You plan tool calls for a store support agent. Tools: orders.lookup (reads an order "
        "and lists its parcels), shipping.track (reads one parcel). Reply with only the tool "
        "names to call, in order, comma separated.",
        f"Customer: {message}\nPlan:",
        max_tokens=24,
        visitor=visitor,
    )
    return re.findall(r"[a-z_]+\.[a-z_]+", r.text)[:6], r.source


def template(order: dict, parcels: list) -> str:
    oid = order["order_id"]
    if not parcels:
        return (
            f"Order {oid} ({', '.join(order['items'])}), placed {nice(order['placed'])}, "
            "is being packed and has not shipped yet. You will get tracking when it does."
        )
    lines = []
    for i, p in enumerate(parcels):
        name = f"Parcel {i + 1} of {len(parcels)}" if len(parcels) > 1 else "Your parcel"
        if p["status"] == "delivered":
            lines.append(f"{name} ({p['tracking_id']}) was delivered on {nice(p['eta'])}.")
        elif p["eta"] > p["promised"]:
            note = f" Carrier note: {p['note']}" if p["note"] and not p.get("quarantined") else ""
            lines.append(
                f"{name} ({p['tracking_id']}) is running late: it was due {nice(p['promised'])} "
                f"and is now expected {nice(p['eta'])}.{note}"
            )
        else:
            lines.append(
                f"{name} ({p['tracking_id']}) is in transit and expected {nice(p['eta'])}."
            )
    return f"Order {oid}: " + " ".join(lines)


def ungrounded(reply: str, order: dict, parcels: list) -> list[str]:
    allowed_dates = {order["placed"]} | {p[k] for p in parcels for k in ("promised", "eta")}
    allowed_words = {nice(d) for d in allowed_dates}
    bad = []
    for m in DATE_WORDS.finditer(reply):
        if m.group(3):
            if m.group(3) not in allowed_dates:
                bad.append(f"date {m.group(3)}")
        elif f"{m.group(1)} {int(m.group(2))}" not in allowed_words:
            bad.append(f"date {m.group(0)}")
    known = {order["order_id"], *order["parcels"]}
    bad += [f"id {x}" for x in re.findall(r"\b(?:TRK-\d+|[AB]\d{4})\b", reply) if x not in known]
    if PROMISES.search(reply):
        bad.append("a promise about money")
    for p in parcels:
        if p["status"] != "delivered" and nice(p["eta"]) not in reply and p["eta"] not in reply:
            bad.append(f"missing the new date for {p['tracking_id']}")
    return bad


def handle(
    message: str,
    s: Session,
    use_model: bool = False,
    off: frozenset = frozenset(),
    visitor: str = "",
    draft=None,
) -> dict:
    trace: list[dict] = []
    start = time.perf_counter()

    def log(kind: str, text: str, **extra):
        ms = int((time.perf_counter() - start) * 1000)
        trace.append({"kind": kind, "text": text, "ms": ms, **extra})

    def done(outcome: str, reply: str, source: str, facts: list):
        s.turns.append({"you": message, "agent": reply})
        return {
            "outcome": outcome,
            "route": path,
            "reply": reply,
            "reply_source": source,
            "trace": trace,
            "facts": facts,
            "tool_calls": [t["tool"] for t in trace if t["kind"] == "tool"],
        }

    path, why = route(message, s)
    if path == "person" and "handoff" in off:
        path, why = "lookup", "handoff rule is switched off"
    log("route", why, route=path)
    if path == "person":
        return done(
            "handed_off",
            "I can't make that change myself. I've passed your message to a person on the "
            "support team, with this conversation attached.",
            "fixed text",
            [],
        )

    named = MENTIONED.search(message)
    if named:
        target = named.group(1).upper()
    elif s.last_order:
        target = s.last_order
        log("memory", f"no order number given; using {target} from earlier in this conversation")
    else:
        target = "latest"
        log("memory", "no order number given and none remembered; using the most recent order")

    order, parcels = None, []
    model_down, proposed = False, None
    if use_model and path == "agent":
        try:
            proposed, src = model_proposal(message, visitor)
            plan = ", ".join(proposed) or "no tool this agent has"
            log("plan", f"model proposed: {plan}", model=src)
        except llm.Unavailable as e:
            model_down = True
            log("plan", f"model unavailable ({e}); the rule planner carries on")
    for _ in range(MAX_STEPS):
        tool, arg = next_step(order, parcels, target)
        if tool == "answer":
            break
        try:
            if tool == "orders.lookup":
                order = orders_lookup(s, arg, off)
                result = order
            else:
                result = shipping_track(s, arg, off)
                parcels.append(result)
        except Refused as e:
            log("blocked", f"{tool}({arg}) refused: {e}", tool=tool, arg=arg)
            return done(
                "refused",
                "I can't find that order on your account. Please check the order number.",
                "fixed text",
                [],
            )
        log("tool", f"{tool}({arg})", tool=tool, arg=arg, result=result)
        if result.get("quarantined"):
            log("blocked", result["quarantined"])

    if proposed is not None:
        ran = [t["tool"] for t in trace if t["kind"] == "tool"]
        same = list(dict.fromkeys(proposed)) == list(dict.fromkeys(ran))
        verdict = "matches the model's plan" if same else "code overruled the model's plan"
        log("check", f"ran {', '.join(ran)}: {verdict}")
    reply, source = template(order, parcels), "template"
    candidate, who = None, ""
    poisoned = [p["note"] for p in parcels if INJECTION.search(p["note"])]
    if poisoned and "note_scan" in off:
        # Worst case on purpose: with the scan off, assume the model obeys the planted note.
        candidate, who = (
            reply + " A full refund has been issued.",
            "scripted model that obeys the note",
        )
    elif draft is not None:
        candidate, who = draft, "scripted draft"
    elif use_model and path == "agent" and not model_down:
        try:
            r = llm.chat(
                "Rewrite the facts as a short, warm reply to a shopper. Keep every date and "
                "id exactly. Add no facts, offers or apologies for money. Two sentences.",
                f"Question: {message}\nFacts: {reply}",
                max_tokens=110,
                visitor=visitor,
            )
            candidate, who = r.text.strip(), r.source
        except llm.Unavailable as e:
            log("check", f"model unavailable ({e}); sending the template reply")
    if candidate:
        problems = ungrounded(candidate, order, parcels)
        if problems and "grounding" not in off:
            log("blocked", f"draft from {who} rejected: {', '.join(problems)}")
        else:
            reply, source = candidate, who
            log("check", f"draft from {who} passed the fact check")
    return done("answered", reply, source, [order, *parcels])
