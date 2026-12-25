"""The Monday note to the leadership team. Code writes the decisions and figures; a model may word the reasons."""
import datetime as dt
import json
import os
import re
import threading

import httpx

DAILY_CALLS = 200
SYSTEM = (
    "You write for a director of engineering to colleagues outside engineering. For each change you get the decision, "
    "already made, and its facts. Write one plain sentence per change that says why, at most 25 words, using only the "
    "facts given. Use a figure only exactly as it is written. Do not restate or question the decision. "
    'Answer with JSON only: {"reasons": {"<id>": "<sentence>"}}'
)
VERB = {"ship": "ships this week", "keep": "ships this week, with the old response kept for old apps",
        "patch": "ships after a patch to old apps", "wait": "waits", "drop": "is left out"}
_lock = threading.Lock()
_calls = {"day": None, "n": 0}


def money(x: float) -> str:
    return f"{'-' if x < -0.5 else ''}${abs(x):,.0f}"


def nice(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {d:%B}"


def verb(d: dict) -> str:
    return f"waits until {nice(d['until'])}" if d["kind"] == "wait" else VERB[d["kind"]]


def reason(d: dict, total: int) -> str:
    if not d["breaks"]:
        why = d["unchecked"] or "No app version breaks."
    else:
        why = f"As it is, it breaks {', '.join(d['breaks'])}, used by {100 * d['people_now'] / total:.1f}% of app users."
        if d["kind"] == "keep":
            why += (f" The old response can be removed on {nice(d['until'])}." if d["until"]
                    else " The old response stays for the whole plan.")
    if d["blocked_by"]:
        why += f" '{d['better']}' would be worth more, but it {d['blocked_by'][0].lower()}{d['blocked_by'][1:]}"
    return why


def facts(r: dict) -> list[dict]:
    return [{"id": d["id"], "change": d["title"], "decision": verb(d), "facts": reason(d, r["users_now"])}
            for d in r["decisions"]]


def problem(text: object, fact: dict) -> str:
    """Why a model's sentence is not used. Empty when it passes."""
    if not isinstance(text, str) or not text.strip():
        return "no sentence"
    if len(text) > 300:
        return "too long"
    figures = set(re.findall(r"\d+(?:[.,]\d+)*", " ".join(map(str, fact.values()))))
    strange = [n for n in re.findall(r"\d+(?:[.,]\d+)*", text) if n not in figures]
    if strange:
        return f"the figure {strange[0]} is not in the plan"
    if "week" not in fact["decision"] and re.search(r"(?i)\b(ships?|goes out|go out|launch\w*) (now|today|this week)\b",
                                                    text):
        return "it says the change goes out this week"
    if "ships" in fact["decision"] and re.search(r"(?i)\b(waits?|postponed?|delay\w*|left out|on hold)\b", text):
        return "it says the change is held back"
    return ""


def may_call(today: dt.date) -> bool:
    with _lock:
        if _calls["day"] != today:
            _calls.update(day=today, n=0)
        _calls["n"] += 1
        return _calls["n"] <= DAILY_CALLS


def ask_model(items: list[dict]) -> dict:
    headers = {"user-agent": "old-app-version-release-planner"}
    if key := os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {key}"
    r = httpx.post(
        os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions", headers=headers,
        timeout=httpx.Timeout(25, connect=4),
        json={"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 700, "messages": [
            {"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(items)}]})
    r.raise_for_status()
    text = r.json()["choices"][0]["message"]["content"]
    return json.loads(text[text.index("{"):text.rindex("}") + 1])["reasons"]


def write_note(r: dict, week_of: dt.date) -> dict:
    items = facts(r)
    reasons, source, why = {}, "rules", "No model is connected."
    if items and os.environ.get("LLM_GATEWAY_URL"):
        if not may_call(dt.date.today()):
            why = "Today's model calls are used up."
        else:
            try:
                reasons = ask_model(items)
                if not isinstance(reasons, dict):
                    raise TypeError
                source, why = "model", ""
            except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
                reasons, why = {}, "The model did not give a usable answer."
    lines, refused = [], []
    for item in items:
        text = item["facts"]
        if source == "model":
            bad = problem(reasons.get(item["id"]), item)
            if bad:
                refused.append(f"{item['change']}: {bad}")
            else:
                text = " ".join(reasons[item["id"]].split())
        lines.append(f"- {item['change']}: {item['decision']}. {text}")
    if source == "model" and len(refused) == len(items):
        source, why = "rules", "Every sentence from the model failed the check."
    head = (f"Releases for the week of {nice(week_of.isoformat())}\n\n"
            f"At most {r['broken_pct_peak']:.1f}% of app users lose a screen under this plan. "
            f"Shipping everything as asked would cost {r['as_asked']['broken_pct_peak']:.1f}% of them one.")
    if r["wall"]:
        head += f" Everyone below version {r['wall']} is made to update."
    more = [m for m in r["more_days"] if m["days"]]
    tail = ""
    if more:
        m = max(more, key=lambda m: m["gain"] / m["days"])
        tail = (f"\n\nOne thing that would change this: {m['days']} more {m['team']} "
                f"{'day' if m['days'] == 1 else 'days'} would add {money(m['gain'])} over the plan.")
    warn = "".join(f"\n\nOver the limit by choice: {v}" for v in r["violations"])
    return {"text": head + "\n\n" + "\n".join(lines) + warn + tail, "source": source, "why": why, "refused": refused}
