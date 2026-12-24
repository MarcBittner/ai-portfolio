"""The note to leadership. Rules write it from the plan; a model may reword it, and code checks what the model wrote."""
import os
import re
import time

import httpx

from .solve import hrs

SYSTEM = (
    "You reword a note from a head of IT to the leaders of the company. Plain business words, short sentences, no headings, "
    "no greeting, under 220 words. Keep every request name exactly as written. Use only numbers from the note, in digits, and add no "
    "facts, reasons or promises. Use one sentence each for what we build, what we buy, what we stop and what is not done now, and "
    "keep each month beside its request. Answer with the note only."
)


class Unavailable(Exception):
    pass


class DayCap:
    """Calls left today. Kept in memory, so a restart starts the count again."""

    def __init__(self, limit: int, clock=time.time):
        self.limit, self.clock, self.day, self.used = limit, clock, None, 0

    def take(self) -> bool:
        day = int(self.clock() // 86400)
        if day != self.day:
            self.day, self.used = day, 0
        if self.used >= self.limit:
            return False
        self.used += 1
        return True


def _names(plan: dict, *kinds: str, duty: bool | None = None) -> str:
    rows = [c for c in plan["choices"] if c["kind"] in kinds and (duty is None or bool(c["due"]) is duty)]
    return "; ".join(c["title"] + (f" (month {c['live']})" if c["live"] else "") for c in rows)


def by_rules(plan: dict, budget: float) -> str:
    out = []
    if plan["fits"]:
        duties = _names(plan, "build", "buy", "stop", duty=True)
        if duties:
            out.append(f"Work with a fixed date is on time. Live from: {duties}.")
    else:
        need = ", ".join(f"{hrs(s['hours'])} {s['skill']} hours in month {s['month']}" for s in plan["shortages"])
        late = "; ".join(c["title"] for c in plan["choices"] if c["id"] in plan["impossible"])
        out.append("IT cannot keep its fixed dates with the people and money it has.")
        if need:
            out.append(f"Short: {need}.")
        if plan["money_short"]:
            out.append(f"Money is short by ${plan['money_short']:,.0f}.")
        if late:
            out.append(f"No option makes the date for: {late}.")
        out.append("New requests wait until this is settled.")
    for kind, words in (("build", "We build"), ("buy", "We buy"), ("stop", "We stop")):
        names = _names(plan, kind, duty=False)
        if names:
            out.append(f"{words}: {names}.")
    for c in plan["choices"]:
        if c["kind"] == "wait" and plan["fits"]:
            out.append(f"Not now: {c['title']}. {c['reason']}")
    if plan["fits"]:
        back = plan["hours_back_at_end"]
        out.append(f"When all of this is live, staff get {back:,} hours a month back." if back >= 0
                   else f"When all of this is live, staff spend {-back:,} more hours a month.")
        out.append(f"Extra money over twelve months: ${plan['spend']:,} of ${budget:,.0f}." if plan["spend"] >= 0
                   else f"Over twelve months this saves ${-plan['spend']:,}.")
        if plan["contractor_cost"]:
            out.append(f"${plan['contractor_cost']:,} of that is for a contractor.")
    return "\n".join(out)


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


SAYS = {
    "build": r"\b(build|builds|built|building)\b", "buy": r"\b(buy|buys|bought|buying)\b",
    "stop": r"\b(stop|stops|stopped|stopping|retire|retired)\b", "wait": r"\b(not now|not done now|wait|waits|later|postponed?|on hold)\b",
}


def _wrong_decision(text: str, rules: str, plan: dict) -> str:
    """Reads the note sentence by sentence: each request must stand with its own decision and month."""
    by_length = sorted(plan["choices"], key=lambda c: -len(c["title"]))
    # Names become marks first, because a name may hold a full stop, a number or the word "buy".
    for n, c in enumerate(by_length):
        text = re.sub(re.escape(c["title"]), f"\x01{chr(0xE000 + n)}", text, flags=re.IGNORECASE)
    sentences = re.split(r"(?<=[.!?])\s+|\n", text)
    for n, c in enumerate(by_length):
        mark = chr(0xE000 + n)
        mine = [s for s in sentences if mark in s]
        if not mine:
            continue
        if c["title"] not in rules:
            return f"it brought up “{c['title']}”, which the plan's note does not"
        said = [{k for k, words in SAYS.items() if re.search(words, s, re.IGNORECASE)} for s in mine]
        clean = [s for s, kinds in zip(mine, said, strict=True) if kinds == {c["kind"]} or (c["due"] and kinds <= {c["kind"]})]
        alone = [kinds for s, kinds in zip(mine, said, strict=True) if s.count("\x01") == 1]
        if c["kind"] in SAYS and (not clean or any(kinds and c["kind"] not in kinds for kinds in alone)):
            return f"it did not say clearly what happens to “{c['title']}”"
        if c["live"] and not any(str(c["live"]) in _numbers(s) for s in clean):
            return f"it lost the month of “{c['title']}”"
    return ""


def fault(text: str, rules: str, plan: dict) -> str:
    """Empty when the model's note may be shown, else why it is thrown away."""
    strange = _numbers(text) - _numbers(rules)
    if strange:
        return f"it used {min(strange)}, which is not in the plan"
    lost = [c["title"] for c in plan["choices"] if c["kind"] != "keep" and c["title"] in rules and c["title"].lower() not in text.lower()]
    if lost:
        return f"it left out “{lost[0]}”"
    wrong = _wrong_decision(text, rules, plan)
    if wrong:
        return wrong
    if len(text.split()) > 300:
        return "it was too long"
    if not plan["fits"] and not re.search(r"\b(short|cannot|can't|not enough)\b", text, re.IGNORECASE):
        return "it did not say that the fixed dates cannot be kept"
    return ""


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


async def reword(rules: str) -> tuple[str, str]:
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": rules}], "max_tokens": 700}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"user-agent": "it-build-buy-stop-planner"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            reply = await client.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=headers)
            reply.raise_for_status()
            data = reply.json()
        if data.get("x_tier") == "offline":
            raise Unavailable
        text = data["choices"][0]["message"]["content"].strip()
        if not text:
            raise Unavailable
        return text, str(data.get("x_label") or data.get("model") or "language model")[:60]
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        raise Unavailable from error
