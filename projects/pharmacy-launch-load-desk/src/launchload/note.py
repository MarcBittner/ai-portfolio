"""The note to the chief executive. Code writes dates, totals and the request; a model may word the reasons."""
import asyncio
import json
import os
import re

import httpx

from .model import Scenario

MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
DATE = re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?(?: of)? {MONTH}\b|\b{MONTH} \d{{1,2}}(?:st|nd|rd|th)?\b"
                  r"|\b\d{4}-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", re.IGNORECASE)
MONTH_NAME = re.compile(r"\b(?:January|February|March|April|June|July|August|September|October|November|December)\b"
                        r"|(?<=[a-z,] )May\b")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
NUMBER_WORD = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty"
                         r"|hundreds?|thousands?|millions?|dozens?|half|double|twice)\b", re.IGNORECASE)
PROMISE = re.compile(r"\b(guarantee\w*|certain(?:ly)?|risk[- ]free|no risk|100% safe)\b", re.IGNORECASE)
SYSTEM = (
    "You word the reasons in a note from a chief technology officer to the chief executive about partner launch dates of "
    "a mail-order pharmacy. The dates and totals are already in the note. Use only the facts given. Reply with JSON only: "
    "{\"launches\": {id: one plain sentence with the reason for that launch, for every launch id}}. Write no date and no "
    "month. Use digits for numbers. Promise nothing.")


def facts(s: Scenario, today: dict, plan: dict) -> dict:
    rows = plan["launches"]
    return {
        "hold": plan["hold"], "late_today": today["late"], "late_plan": plan["late"], "net_today": today["net"], "net_plan": plan["net"],
        "legal_weeks": plan["legal_weeks"],
        "launches": [{k: r[k] for k in ("id", "name", "promised", "built", "live", "first", "state", "small_running", "offer_pct",
                                        "verdict", "why", "weeks_late")} for r in rows],
        "moved": sum(1 for r in rows if r["weeks_late"]),
        "legal": [{"name": i.name, "ready": w["ready"], "missed_weeks": w["missed_weeks"]}
                  for w in plan["work"] for i in s.items if i.id == w["id"] and i.kind == "legal"],
        "can_wait": plan["can_wait"],
        "leans_on": [{"name": x["name"], "moves": x["moves"], "late": x["late"]} for x in plan["leans_on"][:1]]}


def problem(draft: object, f: dict) -> str:
    """Why a draft may not be shown, or an empty string."""
    if not isinstance(draft, dict) or not isinstance(draft.get("launches"), dict):
        return "The model did not answer in the form asked for"
    if set(draft["launches"]) - {x["id"] for x in f["launches"]}:
        return "The model wrote about a launch that is not in the plan"
    for x in f["launches"]:
        text = draft["launches"].get(x["id"])
        if not isinstance(text, str) or not text.strip():
            return f"The model left out {x['name']}"
        if len(text) > 600:
            return "The model wrote too much"
        said = DATE.search(text) or MONTH_NAME.search(text)
        if said:
            return f"The model wrote the date {said[0]} for {x['name']}, and dates come from the plan only"
        said = PROMISE.search(text)
        if said:
            return f'The model promised too much: "{said[0].lower()}"'
        allowed = {float(n.replace(",", "")) for n in NUMBER.findall(DATE.sub(" ", x["why"]))}
        n = next((n for n in NUMBER.findall(text) if float(n.replace(",", "")) not in allowed), None)
        if n:
            return f"The model gave {x['name']} the number {n}, which is not in its reason"
        word = NUMBER_WORD.search(re.sub(r"\b(this|the) half\b", " ", text, flags=re.IGNORECASE))
        if word:
            return f'The model wrote "{word[0].lower()}" as a word, so it could not be checked'
    return ""


def opening(f: dict) -> str:
    out = (f"The list as it stands would leave {f['late_today']:,} prescriptions late." if f["late_today"]
           else "The list as it stands leaves no prescription late.")
    if not f["hold"]:
        return out
    out += f" This plan leaves {f['late_plan']:,} late." if f["late_plan"] else " This plan leaves none late."
    gap = f["net_today"] - f["net_plan"]
    return out + (f" It earns ${gap:,} less over the 26 weeks." if gap > 0 else f" It earns ${-gap:,} more over the 26 weeks."
                  if gap < 0 else " It earns the same over the 26 weeks.")


def start(x: dict) -> str:
    """When a launch starts, beside what was promised."""
    if x["verdict"] == "Later":
        return "not in this half."
    if x["small_running"]:
        return f"{x['state']} instead of {x['promised']}."
    if not x["live"]:
        return f"not in this half, promised for {x['promised']}."
    return f"{x['live']} instead of {x['promised']}." if x["weeks_late"] else f"{x['live']}, as promised."


def request(f: dict) -> str:
    if f["late_plan"] or f["legal_weeks"]:
        return "These dates are not ready to approve: " + " and ".join(
            (["prescriptions would be late"] if f["late_plan"] else [])
            + (["a legal date would be missed"] if f["legal_weeks"] else [])) + "."
    return ("Please approve the new dates, so that partners hear them from us first." if f["moved"]
            else "No date moves, so there is nothing to approve.")


def assemble(reasons: dict, f: dict) -> str:
    """A model only ever fills `reasons`. Dates, totals, legal dates, risk and the request are written here."""
    out = [opening(f), ""]
    out += [f"- {x['name']}: {start(x)} {reasons[x['id']].strip()}" for x in f["launches"]] + [""]
    for x in f["legal"]:
        weeks = "1 week" if x["missed_weeks"] == 1 else f"{x['missed_weeks']} weeks"
        out.append(f"Legal date, {x['name']}: " + (f"missed by {weeks}." if x["missed_weeks"] else f"met, ready {x['ready']}."))
    for x in f["leans_on"]:
        moves = "; ".join([f"{m['name']}: {m['after']}" for m in x["moves"]]
                          + ([f"{x['late']:,} more prescriptions are late"] if x["late"] > 0 else []))
        out.append(f"Biggest risk: if \"{x['name']}\" gives half of what we count on, then {moves or 'the plan gets worse'}.")
    if f["can_wait"]:
        out.append("Can wait with no effect on this plan: " + "; ".join(x["name"] for x in f["can_wait"]) + ".")
    return "\n".join(out + ["", request(f)])


def rule_text(f: dict) -> str:
    return assemble({x["id"]: x["why"] for x in f["launches"]}, f)


async def gateway(system: str, prompt: str) -> tuple[str, str]:
    """One OpenAI-compatible chat completion."""
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions" if url.endswith("/v1") else "/v1/chat/completions"
    headers = {"user-agent": "launch-load-desk"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 700}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(url, json=body, headers=headers)
        r.raise_for_status()
        d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model behind the gateway")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "language model")[:60]


async def write(f: dict, chat) -> dict:
    reason = "No model is connected"
    if chat:
        try:
            text, label = await asyncio.wait_for(chat(SYSTEM, json.dumps(f)), 25)
            found = re.search(r"\{.*\}", text or "", re.DOTALL)
            draft = json.loads(found[0]) if found else None
            reason = problem(draft, f)
            if not reason:
                return {"text": assemble(draft["launches"], f), "source": "model", "label": label, "reason": ""}
        except json.JSONDecodeError:
            reason = "The model did not answer in the form asked for"
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError,
                httpx.HTTPError, httpx.InvalidURL, TimeoutError):
            reason = "The model did not answer"
    return {"text": rule_text(f), "source": "rules", "label": "", "reason": reason}
