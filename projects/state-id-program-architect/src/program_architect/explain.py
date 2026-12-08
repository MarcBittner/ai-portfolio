"""Executive wording. Code owns the facts; a model reply is kept only if every figure in it appears
in the facts it was given."""

from __future__ import annotations

import re
from typing import Any

from . import data, llm

BRIEF_SYSTEM = (
    "You are the lead engineer briefing a state agency director before a budget meeting. In at most "
    "4 short plain sentences say whether the program can go live as planned, what it costs, and the "
    "one decision the director must make. Use only the facts and figures given. No new numbers."
)
ASK_SYSTEM = (
    "You are the lead engineer answering a state executive's question in plain language, no jargon. "
    "At most 3 short sentences. Use only the facts and figures given. No new numbers."
)
_NUM = re.compile(r"\d[\d,]*\.?\d*")

QUESTIONS = {
    "replace": "Why not replace the old records system while we are at it?",
    "wallet": "Can we skip the state wallet and rely on phone-maker wallets?",
    "privacy": "What do we tell the legislature about privacy?",
    "first90": "What happens in the first 90 days?",
    "cheaper": "What is the cheapest way to fix the gap?",
}
KEYWORDS = {
    "replace": ("replace", "mainframe", "legacy", "old system", "modernis", "modernize"),
    "wallet": ("wallet", "apple", "google", "phone-maker", "app"),
    "privacy": ("privacy", "track", "legislat", "surveil", "log"),
    "first90": ("90", "first", "start", "kick", "begin"),
    "cheaper": ("cheap", "cost", "budget", "save", "gap", "afford", "drop"),
}


def numbers(text: str) -> set[str]:
    return {m.rstrip(".,").replace(",", "") for m in _NUM.findall(text)}


def valid(text: str, allowed: set[str]) -> bool:
    nums = {n for n in numbers(text) if len(n.replace(".", "")) >= 2}
    return bool(text.strip()) and nums <= allowed


def money(n: int) -> str:
    return f"${n:,}"


def brief_facts(cid: str, res: dict[str, Any], rec: dict[str, Any]) -> str:
    c = data.CUSTOMERS[cid]
    failed = [x for x in res["checks"] if not x["ok"]]
    head = (f"{c['name']}: the proposed design costs {money(res['cost'])} against {money(c['budget'])} "
            f"funded and takes {res['schedule']['total_weeks']} weeks against {c['weeks']} allowed.")
    if not failed:
        return head + " Every requirement and both limits are met."
    names = "; ".join(x["name"] for x in failed)
    rr = rec["result"]
    tail = (f" It fails {len(failed)} check(s): {names}. The cheapest design that meets the requirements "
            f"costs {money(rr['cost'])} and takes {rr['schedule']['total_weeks']} weeks")
    gaps = [t for t in rec["tradeoffs"] if t["kind"] == "relax_caps"]
    if gaps:
        g = gaps[0]
        bits = []
        if g["budget_gap"]:
            bits.append(f"{money(g['budget_gap'])} more funding")
        if g["weeks_gap"]:
            bits.append(f"{g['weeks_gap']} more weeks")
        tail += f", which needs {' and '.join(bits)}."
    elif rr["ready"]:
        tail += " and is inside both limits."
    else:
        tail += "."
    drops = [t for t in rec["tradeoffs"] if t["kind"] == "drop"]
    if drops:
        d = min(drops, key=lambda t: t["cost"])
        tail += f" The only way to stay within the limits is to drop: {d['name'][6:]} ({money(d['cost'])})."
    return head + tail


def ask_facts(topic: str, cid: str, d: dict[str, str], res: dict[str, Any], rec: dict[str, Any]) -> str:
    c = data.CUSTOMERS[cid]
    o = data.OPTIONS
    if topic == "replace":
        a, b = o["legacy"]["replace"], o["legacy"]["batch_export"]
        return (f"Replacing the records system costs {money(a[1])} and takes {a[2]} weeks; a nightly export "
                f"costs {money(b[1])} and takes {b[2]} weeks. Funded budget is {money(c['budget'])}. "
                "Replacement also needs a competitive bid, which adds 12 weeks.")
    if topic == "wallet":
        s, t = o["wallet"]["state_app"], o["wallet"]["third_party"]
        return (f"A state wallet costs {money(s[1])} and takes {s[2]} weeks; third-party wallets cost "
                f"{money(t[1])} and take {t[2]} weeks. "
                + data.REQS["access"]["why"])
    if topic == "privacy":
        ok = data.REQS["privacy"]["ok"](d)
        return ("The design keeps no record of where a credential is shown and never contacts the issuer "
                "when it is used." if ok else
                "The design as it stands records where credentials are shown or contacts the issuer on every "
                "use, so it cannot be described as private. " + data.REQS["privacy"]["why"])
    if topic == "first90":
        ph = res["schedule"]["phases"][0]
        keys = ", ".join(data.OPTIONS[k][d[k]][0] for k in ph["decisions"])
        return (f"The first phase is {ph['title']}. It takes {ph['weeks']} weeks and covers: {keys}. "
                f"Total schedule is {res['schedule']['total_weeks']} weeks.")
    t = rec["tradeoffs"]
    if not t:
        return "The proposed design already meets every requirement and both limits."
    cheapest = min(t, key=lambda x: x["cost"])
    return (f"Cheapest option: {cheapest['name']}, costing {money(cheapest['cost'])} over "
            f"{cheapest['weeks']} weeks. The funded budget is {money(c['budget'])}.")


def topic_for(text: str) -> str | None:
    low = text.lower()
    for tid in QUESTIONS:
        if tid == low:
            return tid
    for tid, words in KEYWORDS.items():
        if any(w in low for w in words):
            return tid
    return None


def _ask(system: str, facts: str, use_llm: bool, visitor: str) -> dict[str, str]:
    if not use_llm or not llm.enabled():
        return {"text": facts, "source": llm.source_label(None)}
    try:
        reply = llm.chat(system, facts, visitor, 110)
    except llm.LimitReached:
        return {"text": facts, "source": "offline rules (free model limit reached)"}
    if reply and valid(reply.text, numbers(facts)):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": facts, "source": llm.source_label(reply, used_fallback=reply is not None)}


def brief(cid: str, res: dict[str, Any], rec: dict[str, Any], use_llm: bool, visitor: str = "") -> dict[str, str]:
    return _ask(BRIEF_SYSTEM, brief_facts(cid, res, rec), use_llm, visitor)


def answer(topic: str, cid: str, d: dict[str, str], res: dict[str, Any], rec: dict[str, Any],
           use_llm: bool, visitor: str = "") -> dict[str, str]:
    return _ask(ASK_SYSTEM, ask_facts(topic, cid, d, res, rec), use_llm, visitor)
