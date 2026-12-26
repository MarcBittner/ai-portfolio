"""The note to the chief executive. A model may write it; the dates and numbers in it are checked against the plan."""
import asyncio
import json
import os
import re

import httpx

from .model import Scenario

MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
DATE = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? {MONTH}\b|\b{MONTH} (\d{{1,2}})(?:st|nd|rd|th)?\b", re.IGNORECASE)
ISO = re.compile(r"\b\d{4}-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
NUMBER_WORD = re.compile(r"\b(three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty"
                         r"|hundreds?|thousands?|millions?|dozens?|half|double|twice)\b", re.IGNORECASE)
PROMISE = re.compile(r"\b(guarantee\w*|certain(?:ly)?|risk[- ]free|no risk|100% safe)\b", re.IGNORECASE)
SYSTEM = (
    "You write a short note from a chief technology officer to the chief executive about partner launch dates of a "
    "mail-order pharmacy. Use only the facts given. Write dates as they are given, like 3 May. Use digits for numbers. "
    "Reply with JSON only: {\"opening\": two sentences on what the plan avoids and what it costs, \"launches\": "
    "{id: one sentence with the start date and the reason, for every launch id}, \"ask\": one sentence on what to "
    "approve}. No dates in opening or ask. Promise nothing.")


def facts(s: Scenario, today: dict, plan: dict) -> dict:
    rows = plan["launches"]
    return {
        "late_today": today["late"], "late_plan": plan["late"], "net_today": today["net"], "net_plan": plan["net"],
        "launches": [{k: r[k] for k in ("id", "name", "promised", "built", "live", "first", "state", "small_running", "offer_pct",
                                        "verdict", "why", "weeks_late")} for r in rows],
        "moved": sum(1 for r in rows if r["weeks_late"]), "on_time": plan["on_time"],
        "legal": [{"name": i.name, "ready": w["ready"], "missed_weeks": w["missed_weeks"]}
                  for w in plan["work"] for i in s.items if i.id == w["id"] and i.kind == "legal"],
        "can_wait": plan["can_wait"],
        "leans_on": [{"name": x["name"], "moves": x["moves"], "net": x["net"]} for x in plan["leans_on"][:1]],
        "safe_line": 100 - s.reserve_pct}


def dates(text: str) -> list[str]:
    return [f"{int(a or d)} {(b or c)[:3].lower()}" for a, b, c, d in DATE.findall(text)]


def unknown_number(text: str, allowed: set[float]) -> str | None:
    return next((n for n in NUMBER.findall(text) if float(n.replace(",", "")) not in allowed), None)


def problem(draft: object, f: dict) -> str:
    """Why a draft may not be shown, or an empty string."""
    if not isinstance(draft, dict) or not isinstance(draft.get("launches"), dict) or not all(
            isinstance(draft.get(k), str) and draft[k].strip() for k in ("opening", "ask")):
        return "The model did not answer in the form asked for"
    if set(draft["launches"]) - {x["id"] for x in f["launches"]}:
        return "The model wrote about a launch that is not in the plan"
    totals = {f["late_today"], f["late_plan"], f["net_today"], f["net_plan"], abs(f["net_today"] - f["net_plan"]),
              f["moved"], f["on_time"], len(f["launches"])}
    for part in ("opening", "ask"):
        if dates(draft[part]) or ISO.search(draft[part]):
            return f"The model put a date in the {part}"
    parts = [("total", draft["opening"], totals), ("total", draft["ask"], totals)]
    for x in f["launches"]:
        text = draft["launches"].get(x["id"])
        if not isinstance(text, str) or not text.strip():
            return f"The model left out {x['name']}"
        iso = ISO.search(text)
        if iso:
            return f"The model wrote {iso[0]} for {x['name']}, not a date as the plan writes it"
        known = {" ".join(x[k].lower().split()[:2]) for k in ("promised", "built", "live", "first") if x[k]}
        known |= set(dates(x["why"]))
        wrong = next((d for d in dates(text) if d not in known), None)
        if wrong:
            return f"The model gave {x['name']} the date {wrong}, which is not in the plan"
        if x["small_running"] and (" ".join(x["first"].lower().split()[:2]) not in dates(text)
                                   or f"{x['offer_pct']}%" not in text):
            return f"The model did not say that {x['name']} starts at {x['offer_pct']}% on {x['first']}"
        if x["live"] and " ".join(x["live"].lower().split()[:2]) not in dates(text):
            return f"The model did not give {x['name']} its date, {x['live']}"
        if not x["live"] and not x["small_running"] and not re.search(r"\bnot\b[^.]*\bhalf\b", text, re.IGNORECASE):
            return f"The model did not say that {x['name']} is not in this half"
        numbers = {float(n.replace(",", "")) for n in NUMBER.findall(x["why"])} | {x["weeks_late"]}
        parts.append((x["name"], DATE.sub(" ", text), numbers | ({x["offer_pct"]} if x["small_running"] else set())))
    for where, text, allowed in parts:
        if len(text) > 600:
            return "The model wrote too much"
        said = PROMISE.search(text)
        if said:
            return f'The model promised too much: "{said[0].lower()}"'
        n = unknown_number(text, allowed)
        if n:
            return f"The model gave the {where} number {n}, which is not in the plan"
        word = NUMBER_WORD.search(re.sub(r"\b(this|the) half\b", " ", text, flags=re.IGNORECASE))
        if word:
            return f'The model wrote "{word[0].lower()}" as a word, so it could not be checked'
    return ""


def rule_parts(f: dict) -> dict:
    late = (f"The list as it stands would leave {f['late_today']:,} prescriptions late. " if f["late_today"]
            else "The list as it stands leaves no prescription late. ")
    late += f"This plan leaves {f['late_plan']:,} late. " if f["late_plan"] else "This plan leaves none late. "
    gap = f["net_today"] - f["net_plan"]
    late += (f"It earns ${gap:,} less over the 26 weeks." if gap > 0 else f"It earns ${-gap:,} more over the 26 weeks."
             if gap < 0 else "It earns the same over the 26 weeks.")
    lines = {}
    for x in f["launches"]:
        if x["verdict"] == "Later":
            lines[x["id"]] = x["why"]
        elif x["small_running"]:
            lines[x["id"]] = f"{x['state']} instead of {x['promised']}. {x['why']}"
        elif not x["live"]:
            lines[x["id"]] = f"not in this half. {x['why']}"
        elif x["weeks_late"]:
            lines[x["id"]] = f"{x['live']} instead of {x['promised']}. {x['why']}"
        else:
            lines[x["id"]] = f"{x['live']}, as promised. {x['why']}"
    ask = "Please approve the new dates, so that partners hear them from us first." if f["moved"] else (
        "No date moves, so there is nothing to approve.")
    return {"opening": late, "launches": lines, "ask": ask}


def assemble(parts: dict, f: dict) -> str:
    """The lines a model never writes, legal dates, risk and work to pause, are always added by code."""
    out = [parts["opening"].strip(), ""]
    out += [f"- {x['name']}: {parts['launches'][x['id']].strip()}" for x in f["launches"]] + [""]
    for x in f["legal"]:
        out.append(f"Legal date, {x['name']}: " + (
            f"missed by {x['missed_weeks']} weeks." if x["missed_weeks"] else f"met, ready {x['ready']}."))
    for x in f["leans_on"]:
        moves = "; ".join(f"{m['name']}: {m['after']}" for m in x["moves"])
        out.append(f"Biggest risk: if \"{x['name']}\" gives half of what we count on, then {moves or 'the plan gets worse'}.")
    if f["can_wait"]:
        out.append("Can wait with no effect on this plan: " + "; ".join(x["name"] for x in f["can_wait"]) + ".")
    return "\n".join(out + ["", parts["ask"].strip()])


def rule_text(f: dict) -> str:
    return assemble(rule_parts(f), f)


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
                return {"text": assemble(draft, f), "source": "model", "label": label, "reason": ""}
        except json.JSONDecodeError:
            reason = "The model did not answer in the form asked for"
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError,
                httpx.HTTPError, httpx.InvalidURL, TimeoutError):
            reason = "The model did not answer"
    return {"text": rule_text(f), "source": "rules", "label": "", "reason": reason}
