"""The Monday note. A model behind an OpenAI-style chat completions address may word it; code decides what is true and throws away a draft that disagrees."""
import json
import os
import re
import threading
import time

import httpx

HOURLY = 40
SYSTEM = """You write a short Monday note from a head of engineering to the lead of an AI safety testing division.
Use only the facts given. Never add a number, name, cause or promise that is not in them. Plain words, no greeting.
Answer with one JSON object and nothing else:
{"opening": "one or two sentences that name the first build and say why",
 "reports": [{"id": "...", "status": "on time" or "late", "line": "one sentence on this report"}],
 "ask": "one sentence: the decision needed from the division lead"}
Give every report exactly once, with its status copied from the facts."""

_calls: list[float] = []
_lock = threading.Lock()


def facts(d: dict) -> dict:
    return {
        "reports_on_time": d["kept"], "reports_total": len(d["reports"]),
        "reports_late": len(d["reports"]) - d["kept"],
        "first_build": d["this_week"][0]["name"] if d["this_week"] else None,
        "engineers_on_it": d["this_week"][0]["engineers"] if d["this_week"] else 0,
        "also_this_week": [{"name": b["name"], "engineers": b["engineers"]} for b in d["this_week"][1:]],
        "why_first": d["builds"][0]["why"] if d["builds"] else "",
        "on_hold": [h["name"] for h in d["hold"]],
        "reports": [{"id": r["id"], "name": r["name"], "status": "on time" if r["on_time"] else "late",
                     "scope": r["scope"], "delivered": r["delivered"], "due_week": r["due"],
                     **({} if r["on_time"] else {"why": r["why"], "scope_that_holds": r["ways_out"]["scope"],
                                                 "week_that_holds": r["ways_out"]["due"]})} for r in d["reports"]],
    }


UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
# "One" is mostly a pronoun, so on its own it is not read as a number.
WORDS = {w: str(n) for n, w in enumerate(UNITS) if n != 1} | {
    t + (f"{sep}{UNITS[u]}" if u else ""): str(20 + 10 * k + u)
    for k, t in enumerate(TENS) for u in range(10) for sep in " -"}
SPELLED = re.compile(r"\b(" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")\b", re.IGNORECASE)


def _digits(text: str) -> str:
    return SPELLED.sub(lambda m: WORDS[m[0].lower()], text.replace(",", ""))


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", _digits(text)))


def _counts(text: str) -> set[str]:
    text = _digits(re.sub(r"\bone (?=(?:out )?of )", "1 ", text, flags=re.IGNORECASE))
    return {f"{a} of {b}" for a, b in re.findall(r"(\d+) (?:out )?of (?:the )?(\d+)", text)}


def _true_counts(reports: list[dict]) -> set[str]:
    return {f"{r['delivered']} of {r['scope']}" for r in reports} | _counts(" ".join(r.get("why", "") for r in reports))


def problem(answer, f: dict) -> str:
    """Empty when the draft agrees with the plan, else the reason it is not shown."""
    if not (isinstance(answer, dict) and isinstance(answer.get("opening"), str) and isinstance(answer.get("ask"), str)
            and isinstance(answer.get("reports"), list) and all(isinstance(r, dict) for r in answer["reports"])):
        return "The draft did not have the agreed form."
    rows = {r["id"]: r for r in f["reports"]}
    got = [r.get("id") for r in answer["reports"]]
    if sorted(map(str, got)) != sorted(rows):
        return "The draft left out, repeated or made up a report."
    for r in answer["reports"]:
        true = rows[r["id"]]
        if r.get("status") != true["status"]:
            return f"The draft gave the wrong status for {true['name']}."
        if not isinstance(r.get("line"), str):
            return "The draft did not have the agreed form."
        wrong = _numbers(r["line"]) - _numbers(json.dumps(true)) or _counts(r["line"]) - _true_counts([true])
        if wrong:
            return f"The draft used a number that is not in the plan for {true['name']}: {', '.join(sorted(wrong))}."
        if true["status"] == "late" and re.search(r"\bon (time|track|schedule)\b", r["line"], re.IGNORECASE):
            return f"The draft called {true['name']} on time. It is late."
    if f["first_build"] and f["first_build"].lower() not in answer["opening"].lower():
        return "The draft did not name the first build."
    free = answer["opening"] + " " + answer["ask"]
    wrong = _numbers(free) - _numbers(json.dumps(f)) or (
        _counts(free) - _true_counts(f["reports"]) - {f"{f['reports_on_time']} of {f['reports_total']}"})
    if wrong:
        return f"The draft used a number that is not in the plan: {', '.join(sorted(wrong))}."
    return ""


def template(f: dict) -> dict:
    if f["first_build"]:
        n = f["engineers_on_it"]
        opening = f"This week {n} engineer{'s go' if n != 1 else ' goes'} on: {f['first_build']}. {f['why_first']}"
        if f["also_this_week"]:
            opening += " Also this week: " + ", ".join(f"{b['engineers']} on {b['name']}" for b in f["also_this_week"]) + "."
    else:
        opening = "No build is started this week."
    opening += f" {f['reports_on_time']} of {f['reports_total']} reports make their date."
    lines, asks = [], []
    for r in f["reports"]:
        if r["status"] == "on time":
            lines.append({**r, "line": f"{r['name']}: all {r['scope']} scenarios by week {r['due_week']}."})
            continue
        lines.append({**r, "line": f"{r['name']}: {r['delivered']} of {r['scope']} by week {r['due_week']}. {r['why']}"})
        ways = [w for w in (r["scope_that_holds"] and f"a scope of {r['scope_that_holds']}",
                            r["week_that_holds"] and f"week {r['week_that_holds']}") if w]
        asks.append(f"{r['name']}: " + (f"agree {' or '.join(ways)} with the partner." if ways
                                        else "neither less scope nor a later date in this plan saves it. Decide if we stop."))
    return {"opening": opening, "reports": lines, "ask": " ".join(asks) or "Nothing new. Please confirm the order."}


def render(answer: dict, f: dict) -> str:
    status = {r["id"]: r["status"] for r in f["reports"]}
    lines = [f"- [{status[r['id']].upper()}] {r['line'].strip()}" for r in answer["reports"]]
    hold = f"\n\nOn hold: {', '.join(f['on_hold'])}." if f["on_hold"] else ""
    return f"{answer['opening'].strip()}\n\n" + "\n".join(lines) + hold + f"\n\nTo decide: {answer['ask'].strip()}"


def call_model(prompt: str) -> tuple[object, str]:
    with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= HOURLY:
            raise RuntimeError("hourly limit")
        _calls.append(now)
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", timeout=30,
                   headers={"user-agent": "redteam-build-order-desk"},
                   json={**({"model": m} if (m := os.environ.get("LLM_MODEL")) else {}),
                         "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                         "max_tokens": 900})
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model")
    text = d["choices"][0]["message"]["content"]
    return json.loads(text[text.index("{"):text.rindex("}") + 1]), str(d.get("x_label") or d.get("model") or "language model")


def write(d: dict) -> dict:
    f = facts(d)
    reason = "No model is connected."
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            answer, label = call_model(json.dumps(f))
            reason = problem(answer, f)
            if not reason:
                return {"text": render(answer, f), "by_model": True, "source": label,
                        "checked": "Its reports, statuses and numbers agree with the plan."}
            reason += " It was thrown away."
        except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, LookupError, ValueError, TypeError, AttributeError):
            reason = "The model gave no answer that could be used."
    return {"text": render(template(f), f), "by_model": False, "source": "fixed rules", "checked": reason}
