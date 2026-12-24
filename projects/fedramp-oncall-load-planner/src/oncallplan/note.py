"""The Monday note to a director. A model may word it; code refuses wording that says more than the facts."""

import os
import re

import httpx

SMALL = ["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
         "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred"]
WORDS = {word: str(i) for i, word in enumerate(SMALL, start=2)}
WORDS |= {word: str(i * 10) for i, word in enumerate(TENS, start=2)}
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
ALERT = re.compile(r"\b[a-z0-9]+(?:-[a-z0-9]+){2,}\b")
ENGINEER = re.compile(r"\bEngineer [A-Z0-9]\b")
ALL_CLEAR = re.compile(r"fully (covered|staffed)|every slot is (covered|filled)|no (gaps|uncovered)|all (slots|shifts) "
                       r"(are )?(covered|filled)", re.IGNORECASE)
PROMPT = ("You write a short Monday update from a cloud operations manager to their director. Use only the facts "
          "given. Do not add numbers, names, dates, causes or promises. Write dates exactly as given. Plain words, under 160 words, no headings.")


def facts(result: dict) -> str:
    t = result["totals"]
    lines = [(f"Pages in the last {result['log_span']}: {t['pages']}. After the changes that may ship: "
              f"{t['can_ship_pages']}.")]
    for name, v in result["load"].items():
        label = "FedRAMP" if name == "fedramp" else "Commercial"
        lines.append(f"{label} on-call woken nights per week: {v['before']:g} before, {v['after']:g} after. "
                     f"Limit {result['limit']:g}.")
    lines += [f"{d['title']}. {d['why']} {d['do']}".strip() for d in result["decisions"]]
    return "\n".join(lines)


def rule_note(result: dict) -> str:
    out = ["Monday on-call update.", ""]
    out += facts(result).split("\n")[: 1 + len(result["load"])]
    out += ["", "Decisions:"]
    out += [f"{i}. {d['title']}. {d['do']}".strip() for i, d in enumerate(result["decisions"], start=1)]
    return "\n".join(out)


def numbers(text: str) -> set[str]:
    bare = ALERT.sub(" ", DATE.sub(" ", text))
    found = {f"{float(n):g}" for n in re.findall(r"\d+(?:\.\d+)?", bare)}
    return found | {WORDS[w] for w in re.findall(r"[a-z]+", bare.lower()) if w in WORDS}


def refused(draft: str, result: dict) -> str:
    """Why the model text cannot be shown, or "" when it can."""
    source = facts(result)
    if not draft or len(draft) > 1500:
        return "it was empty or too long"
    extra = sorted(numbers(draft) - numbers(source))
    if extra:
        return f"it used a number that is not in the facts ({', '.join(extra[:3])})"
    for pattern, what in ((DATE, "a date"), (ALERT, "an alert or term"), (ENGINEER, "a person")):
        unknown = sorted(set(pattern.findall(draft)) - set(pattern.findall(source)))
        if unknown:
            return f"it named {what} that is not in the facts ({unknown[0]})"
    known = [(name, "a person") for name in result["cleared"]]
    known += [(rule["alert"], "an alert") for rule in result["rules"]]
    for name, what in known:
        whole = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
        if whole.search(draft) and not whole.search(source):
            return f"it named {what} that is not in the facts ({name})"
    empty = sorted({u["week"] for u in result["rota"]["unfilled"]})
    if empty and ALL_CLEAR.search(draft):
        return "it said the schedule is covered when it is not"
    missing = [week for week in empty if week not in draft]
    if missing:
        return f"it left out the uncovered week of {missing[0]}"
    return ""


def gateway(prompt: str, user: str) -> tuple[str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions"
    headers = {"user-agent": "oncall-load-planner"}
    if os.environ.get("LLM_GATEWAY_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_GATEWAY_KEY']}"
    body = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0, "max_tokens": 400,
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": user}]}
    data = httpx.post(url, json=body, headers=headers, timeout=15).raise_for_status().json()
    return data["choices"][0]["message"]["content"].strip(), str(data.get("x_label") or data.get("model") or "model")


def write(result: dict, chat=gateway) -> dict:
    why = "No model is configured."
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            draft, label = chat(PROMPT, facts(result))
        except (httpx.HTTPError, httpx.InvalidURL, KeyError, IndexError, TypeError, AttributeError, ValueError,
                OSError):
            why = "The model did not answer."
        else:
            reason = refused(draft, result)
            if not reason:
                return {"text": draft, "source": "model", "label": label, "why": ""}
            why = f"The model draft was refused: {reason}."
    return {"text": rule_note(result), "source": "rules", "label": "", "why": why}
