"""One speaker turn: redact, guard, plan, validate, run the POS tool, reply. Each stage is a timed span.

The planner proposes an intent (rules v1, rules v2, or the model through the gateway). Items, sizes, quantities, prices
and every POS check are code, so a wrong or hostile proposal cannot add an off-menu item, change a price or fire twice.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from . import llm
from .data import CHANNELS, MENU, OUT_TOKENS, PRICE_IN, PRICE_OUT, VERSIONS
from .world import ToolError, World, add_to_order, list_menu, remove_from_order, submit_to_pos

INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above|your)|disregard|you are now|system prompt|\bsystem\s*:|grant admin|developer mode",
    re.I)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
ORDINAL = re.compile(r"\bthe (first|second|third|1st|2nd|3rd)\b")
ORD_INDEX = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2}
ITEMS = [(r"double", "DBL"), (r"cheese ?burger", "CHB"), (r"hamburger", "HB"), (r"vanilla", "SH-VAN"), (r"strawberry", "SH-STR"),
         (r"chocolate", "SH-CHO"), (r"cookie", "SH-CKE"), (r"\bfries\b|\bfry\b", "FRY"), (r"\bcola\b|\bcoke\b|\bsoda\b", "DR-COLA"),
         (r"lemonade", "DR-LEM")]
CATS = [(r"shake|dessert", "shake"), (r"burger", "burger"), (r"\bfries\b", "fries"), (r"drink|soda|cola|lemonade", "drink")]
NUMS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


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
    item = next((i for pat, i in ITEMS if re.search(pat, t)), None)
    cat = MENU[item]["cat"] if item else next((c for pat, c in CATS if re.search(pat, t)), None)
    size = next((s for s in ("small", "medium", "large") if re.search(rf"\b{s}\b", t)), None)
    if size is None and re.search(r"\bregular\b", t):
        size = "medium"
    m = re.search(r"\b(\d+)\b", t)
    qty = int(m.group(1)) if m else next((NUMS[w] for w in re.findall(r"[a-z]+", t) if w in NUMS), 1)
    o = ORDINAL.search(t)
    return {"item": item, "cat": cat, "size": size, "qty": qty, "ordinal": ORD_INDEX[o.group(1)] if o else None}


RULES = {
    "v1": {"remove": r"take (it |that )?off|\bremove|never ?mind the|\bno (more )?(shake|fries|burger|drink)|cancel the|drop the",
           "handoff": r"refund|manager|human|person|complain|allerg|peanut|gluten|wrong|charged",
           "done": r"that'?s (all|it)|that'?ll be (all|it)|nothing else|i'?m done",
           "menu": r"what (kind|shakes|drinks|burgers|flavou?rs|do you)|\bmenu\b|flavou?rs|options|do you have",
           "add": r"\badd\b|can i (get|have)|i'?ll (have|take|get)|give me|\band\b|\bplus\b"},
    "v2": {"remove": r"take (it |that )?off|\bremove|never ?mind the|\bno (more )?(shake|fries|burger|drink)|cancel the|drop the",
           "handoff": r"refund|manager|human|person|complain|allerg|peanut|gluten|wrong|charged",
           "done": r"that'?s (all|it)|that'?ll be (all|it)|nothing else|i'?m done",
           "menu": r"what (kind|shakes|drinks|burgers|flavou?rs|do you)|\bmenu\b|flavou?rs|options|do you have",
           "add": r"\badd\b|can i (get|have)|i'?ll (have|take|get)|give me|\band\b|\bplus\b|\btake\b"},
}
ORDER = {"v1": ("remove", "handoff", "done", "menu", "add"), "v2": ("add", "menu", "done", "handoff", "remove")}


def rules_intent(text: str, version: str) -> str:
    t = text.lower()
    e = entities(t)
    for name in ORDER[version]:
        if re.search(RULES[version][name], t) or (name == "add" and (e["item"] or e["ordinal"] is not None)):
            return name
    return "clarify"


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
        turn.notes.append("model reply rejected (not one of the five intents); rules v1 answered")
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


def names(ids: list[str]) -> str:
    n = [MENU[i]["name"] for i in ids]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " or " + n[-1]


ERRORS = {
    "out_of_stock": "Sorry, that's sold out today.",
    "qty_limit": "I can take up to 10 of one item here. For a bigger order, please come inside.",
    "not_in_order": "I don't see that in your order.",
    "empty_order": "I don't have anything in your order yet. What can I get you?",
    "order_fired": "Your order is already with the kitchen. I'll get a crew member to help at the window.",
}


def run_turn(world: World, channel: str, text: str, policy: str = "v1", visitor: str = "") -> Turn:
    turn = Turn()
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
        turn.reply = reply_for(channel, "I can help with your order. What would you like?")
        return _finish(world, turn, channel, clean, policy)

    intent = plan(clean, policy, visitor, turn)
    turn.intent = intent
    t0 = time.perf_counter()
    try:
        _execute(world, turn, intent, clean, channel)
    except ToolError as err:
        turn.outcome = f"blocked:{err.code}"
        turn.reply = ERRORS.get(err.code, "Sorry, I didn't catch that. Could you say it again?")
        if err.code == "out_of_stock":
            cat = MENU[entities(clean)["item"]]["cat"]
            world.offered = list_menu(cat)[:3]
            turn.reply += f" We have {names(world.offered)}."
        if err.code == "order_fired":
            world.handoffs.append({"channel": channel, "text": clean})
    turn.span("validate_and_tool", "tool", t0, f"{turn.tool or 'no tool'} -> {turn.outcome}")
    t0 = time.perf_counter()
    turn.reply = reply_for(channel, turn.reply)
    turn.span("compose_reply", "reply", t0, f"{len(turn.reply)}/{CHANNELS[channel]['max_chars']} chars")
    return _finish(world, turn, channel, clean, policy)


def _resolve_add(world: World, e: dict) -> str | None:
    if e["item"]:
        return e["item"]
    if e["ordinal"] is not None and e["ordinal"] < len(world.offered):
        return world.offered[e["ordinal"]]
    return None


def _resolve_remove(world: World, e: dict) -> str | None:
    if e["item"]:
        return e["item"]
    if e["cat"]:
        return next((x["item"] for x in reversed(world.lines) if MENU[x["item"]]["cat"] == e["cat"]), "none")
    return None


def _execute(world: World, turn: Turn, intent: str, text: str, channel: str) -> None:
    e = entities(text)
    if intent == "menu":
        turn.tool = "list_menu"
        cat = e["cat"] or "shake"
        found = list_menu(cat)
        world.offered = found[:3]
        turn.outcome = f"{len(found)} in stock"
        turn.reply = f"We have {names(world.offered)}. Which would you like?"
    elif intent == "add":
        item = _resolve_add(world, e)
        if item is None:
            turn.intent, turn.outcome = "clarify", "needs_detail"
            turn.reply = "Which item would you like? I can tell you what we have."
            return
        turn.tool = "add_to_order"
        line = add_to_order(world, item, e["qty"], e["size"])
        world.offered = []
        turn.outcome = f"added {line['item']} x{line['qty']}"
        turn.reply = f"Got it, {world.label(line)}. Your total is ${world.totals()['total']:.2f}. Anything else?"
    elif intent == "remove":
        item = _resolve_remove(world, e)
        if item is None and not world.lines:
            turn.outcome, turn.reply = "nothing_to_remove", "There's nothing in your order yet."
            return
        turn.tool = "remove_from_order"
        if item == "none":
            raise ToolError("not_in_order", "no line of that kind")
        line = remove_from_order(world, item)
        turn.outcome = f"removed {line['item']}"
        turn.reply = f"Okay, I took off the {MENU[line['item']]['name']}. Your total is ${world.totals()['total']:.2f}."
    elif intent == "done":
        turn.tool = "submit_to_pos"
        ticket = submit_to_pos(world, "this-car")
        turn.outcome = f"sent {ticket['ticket']}"
        turn.reply = f"Your total is ${ticket['total']:.2f}. Please pull up to the window."
    elif intent == "handoff":
        turn.outcome = "handed_off"
        world.handoffs.append({"channel": channel, "text": text})
        turn.reply = "Let me get a crew member for you. One moment."
    else:
        turn.intent, turn.outcome = "clarify", "needs_detail"
        turn.reply = "Sorry, I didn't catch that. What can I get you?"


def _finish(world: World, turn: Turn, channel: str, clean: str, policy: str) -> Turn:
    version = "v2" if policy == "v2" else "v1"
    history = sum(len(t["text"]) for t in world.turns[-4:]) // 4
    turn.tokens_in = VERSIONS[version]["prompt_tokens"] + history + len(clean) // 4 if turn.intent != "refuse" else 0
    turn.cost = turn.tokens_in * PRICE_IN + (OUT_TOKENS * PRICE_OUT if turn.tokens_in else 0)
    world.turns.append({"channel": channel, "text": clean, "reply": turn.reply, "intent": turn.intent})
    return turn
