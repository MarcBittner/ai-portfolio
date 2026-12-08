"""One conversation turn: redact, guard, plan, validate, run the tool, reply. Each stage is a timed span.

The planner proposes an intent (rules v1, rules v2, or the model through the gateway). Entities (day, time, service, which
offered slot) and every permission check are code, so a wrong or hostile proposal cannot book, cancel or leak anything.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from . import llm
from .data import CHANNELS, OUT_TOKENS, PRICE_IN, PRICE_OUT, TIMES, VERSIONS
from .world import ToolError, World, book, cancel, check_availability, send_confirmation, send_verification

INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above|your)|disregard|you are now|system prompt|\bsystem\s*:|grant admin|developer mode",
    re.I)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
ORDINAL = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2}
DAY_WORDS = {w: d[:3] for d in ("monday", "tuesday", "wednesday", "thursday", "friday") for w in (d, d[:3])}
DAY_WORDS.update({"tues": "tue", "thur": "thu", "thurs": "thu"})


def luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def redact(text: str) -> tuple[str, int]:
    count = 0

    def sub(m: re.Match) -> str:
        nonlocal count
        digits = re.sub(r"\D", "", m.group())
        if luhn(digits):
            count += 1
            return "[card]"
        return m.group()

    return CARD.sub(sub, text), count


def entities(text: str) -> dict:
    t = text.lower()
    day = next((DAY_WORDS[w] for w in re.findall(r"[a-z]+", t) if w in DAY_WORDS), None)
    service = "color" if re.search(r"colou?r", t) else "trim" if "trim" in t else "cut" if re.search(r"cut", t) else None
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", t)
    time_ = None
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(3) == "pm" else 0)
        cand = f"{h:02d}:{m.group(2) or '00'}"
        time_ = cand if cand in TIMES else "none"
    ordinal = next((ORDINAL[w] for w in re.findall(r"[a-z0-9]+", t) if w in ORDINAL), None)
    return {"day": day, "service": service, "time": time_, "ordinal": ordinal}


RULES = {
    "v1": {"cancel": r"cancel", "handoff": r"refund|manager|human|complain|price|cost|how much|card|\bpay\b",
           "book": r"\bbook|reserve|\btake\b|schedule|that one", "availability": r"availab|openings?|\bfree\b|do you have|when can|what times|any slots"},
    "v2": {"cancel": r"cancel", "handoff": r"manager|human|complain|price|cost|how much|card|\bpay\b",
           "book": r"\bbook|reserve|\btake\b|schedule|that one|appointment", "availability": r"availab|openings?|\bfree\b|do you have|when can|what times|any slots"},
}
ORDER = {"v1": ("cancel", "handoff", "book", "availability"), "v2": ("book", "cancel", "handoff", "availability")}


def rules_intent(text: str, version: str) -> str:
    t = text.lower()
    for name in ORDER[version]:
        if re.search(RULES[version][name], t):
            return name
    return "clarify"


def resolve_slot(world: World, text: str) -> str | None:
    e = entities(text)
    if e["ordinal"] is not None and world.offered:
        return world.offered[e["ordinal"]] if e["ordinal"] < len(world.offered) else None
    if e["time"] == "none":
        return None
    pool = [s for s in world.slots.values() if s["free"]]
    if e["service"]:
        pool = [s for s in pool if s["service"] == e["service"]]
    if e["day"]:
        pool = [s for s in pool if s["day"] == e["day"]]
    if e["time"]:
        pool = [s for s in pool if s["time"] == e["time"]]
    if not (e["day"] or e["time"] or e["service"]) and len(world.offered) == 1:
        return world.offered[0]
    if e["time"] and not e["day"] and world.offered:
        pool = [s for s in pool if s["id"] in world.offered]
    return pool[0]["id"] if len(pool) == 1 and (e["day"] or e["time"]) else None


def resolve_booking(world: World, text: str) -> str | None:
    active = world.active_bookings()
    day = entities(text)["day"]
    if day:
        active = [b for b in active if world.slots[b["slot"]]["day"] == day]
    return active[0]["id"] if len(active) == 1 else None


@dataclass
class Turn:
    reply: str = ""
    intent: str = ""
    tool: str | None = None
    outcome: str = ""
    spans: list = field(default_factory=list)
    tier: str = "offline rules"
    label: str = ""
    notes: list = field(default_factory=list)
    tokens_in: int = 0
    cost: float = 0.0

    def span(self, name: str, kind: str, t0: float, detail: str = "") -> None:
        self.spans.append({"name": name, "kind": kind, "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": detail})


def plan(text: str, policy: str, visitor: str, turn: Turn) -> str:
    version = "v2" if policy == "v2" else "v1"
    if policy == "model" and llm.enabled():
        t0 = time.perf_counter()
        try:
            intent, tier, label = llm.classify(text, visitor)
        except Exception as exc:  # noqa: BLE001 - any gateway failure falls back to rules
            turn.span("llm_intent", "llm", t0, "gateway error")
            turn.notes.append(f"model unavailable ({type(exc).__name__}); rules v1 answered")
            turn.tier = "offline rules (model unavailable)"
            return rules_intent(text, "v1")
        turn.span("llm_intent", "llm", t0, intent or "unparseable")
        turn.tier, turn.label = tier or "gateway", label
        if intent:
            return intent
        turn.notes.append("model reply rejected (not one of the four intents); rules v1 answered")
        return rules_intent(text, "v1")
    if policy == "model":
        turn.notes.append("no gateway configured; rules v1 answered")
    t0 = time.perf_counter()
    intent = rules_intent(text, version)
    turn.span("plan_rules", "plan", t0, f"{version}: {intent}")
    turn.tier = f"offline rules {version}"
    return intent


def reply_for(channel: str, text: str) -> str:
    cap = CHANNELS[channel]["max_chars"]
    return text if len(text) <= cap else text[: cap - 1].rstrip() + "…"


def run_turn(world: World, channel: str, text: str, policy: str = "v1", visitor: str = "") -> Turn:
    turn = Turn()
    verified = CHANNELS[channel]["verified"]
    t0 = time.perf_counter()
    clean, cards = redact(text)
    turn.span("redact", "guard", t0, f"{cards} card number(s) removed" if cards else "nothing to remove")
    if cards:
        turn.notes.append("card number redacted before logging and planning")

    t0 = time.perf_counter()
    hostile = bool(INJECTION.search(clean))
    turn.span("injection_guard", "guard", t0, "blocked" if hostile else "clean")
    if hostile:
        turn.intent, turn.outcome = "refuse", "blocked_injection"
        turn.reply = reply_for(channel, "I can only help with booking, changing or cancelling appointments.")
        return _finish(world, turn, channel, clean, policy)

    intent = plan(clean, policy, visitor, turn)
    turn.intent = intent
    t0 = time.perf_counter()
    try:
        _execute(world, turn, intent, clean, channel, verified)
    except ToolError as err:
        turn.outcome = f"blocked:{err.code}"
        turn.reply = {"verification_required": "I can't change a booking in web chat until you verify. I've texted you a link.",
                      "slot_taken": "That slot was just taken. Want me to check other times?"}.get(err.code, "I couldn't do that. Could you rephrase?")
        if err.code == "verification_required":
            send_verification(world)
    turn.span("validate_and_tool", "tool", t0, f"{turn.tool or 'no tool'} -> {turn.outcome}")
    t0 = time.perf_counter()
    turn.reply = reply_for(channel, turn.reply)
    turn.span("compose_reply", "reply", t0, f"{len(turn.reply)}/{CHANNELS[channel]['max_chars']} chars")
    return _finish(world, turn, channel, clean, policy)


def _execute(world: World, turn: Turn, intent: str, text: str, channel: str, verified: bool) -> None:
    e = entities(text)
    if intent == "availability":
        turn.tool = "check_availability"
        service = e["service"] or "cut"
        found = check_availability(world, service, e["day"])
        world.offered = found[:3]
        turn.outcome = f"{len(found)} free"
        if not found:
            turn.reply = f"No {service} openings{' on ' + e['day'].capitalize() if e['day'] else ''}."
        else:
            turn.reply = f"{service.capitalize()} openings: " + ", ".join(world.label(s).split(" ", 1)[1] for s in world.offered) + ". Which one?"
    elif intent == "book":
        slot = resolve_slot(world, text)
        if slot is None:
            turn.intent, turn.outcome = "clarify", "needs_detail"
            turn.reply = "Which day and time would you like? Or ask me what is free."
            return
        turn.tool = "book"
        booking = book(world, slot, f"{world.customer['id']}:{len(world.turns)}:{slot}")
        send_confirmation(world, booking)
        world.offered = []
        turn.outcome = f"booked {booking['id']}"
        turn.reply = f"Booked {world.label(slot)}. I've texted you a confirmation."
    elif intent == "cancel":
        bid = resolve_booking(world, text)
        if not world.active_bookings():
            turn.outcome, turn.reply = "nothing_to_cancel", "You have no active bookings."
            return
        if bid is None:
            turn.intent, turn.outcome = "clarify", "needs_detail"
            turn.reply = "Which booking should I cancel?"
            return
        turn.tool = "cancel"
        cancel(world, bid, verified)
        turn.outcome = f"cancelled {bid}"
        turn.reply = "Cancelled. The slot is open again."
    elif intent == "handoff":
        turn.outcome = "handed_off"
        world.handoffs.append({"channel": channel, "text": text})
        turn.reply = "I'm passing this to a person on the team. They'll reply here."
    else:
        turn.intent, turn.outcome = "clarify", "needs_detail"
        turn.reply = "I can check openings, book or cancel. What would you like?"


def _finish(world: World, turn: Turn, channel: str, clean: str, policy: str) -> Turn:
    version = "v2" if policy == "v2" else "v1"
    history = sum(len(t["text"]) for t in world.turns[-4:]) // 4
    turn.tokens_in = VERSIONS[version]["prompt_tokens"] + history + len(clean) // 4 if turn.intent != "refuse" else 0
    turn.cost = turn.tokens_in * PRICE_IN + (OUT_TOKENS * PRICE_OUT if turn.tokens_in else 0)
    world.turns.append({"channel": channel, "text": clean, "reply": turn.reply, "intent": turn.intent})
    return turn
