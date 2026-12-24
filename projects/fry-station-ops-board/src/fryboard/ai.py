"""Shift report. The model writes the sentences; code checks every number against the database."""
import json
import os
import re
import urllib.request

SYSTEM = ("Write a shift report for a restaurant manager from the facts only. Three short sentences. "
          "Use only numbers that appear in the facts. Never guess a cause. If there are minutes with no signal, "
          "say that nothing is known about them. Never say anything was fixed. Plain sentences, no lists. Under 70 words.")
NUMBER = re.compile(r"\d+(?:[:.]\d+)?")
CLAIMS_REPAIR = re.compile(r"\b(fixed|resolved|repaired|solved)\b", re.IGNORECASE)
ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
VALUES = {w: n for n, w in enumerate(ONES)} | {w: 10 * n for n, w in enumerate(TENS, 2)}
VALUES |= {"hundred": 100, "thousand": 1000}
WORD = "|".join(sorted(VALUES, key=len, reverse=True))
NUMBER_WORDS = re.compile(
    rf"\b(?:{WORD})(?:(?:[ -]|(?<=hundred) and |(?<=thousand) and )(?:{WORD}))*\b", re.IGNORECASE)
VAGUE = re.compile(r"\b(half|quarter|dozens?|couple|score|twice|double|hundreds|thousands|(?:an?|\d+)[ -]hours?)\b",
                   re.IGNORECASE)
CLAUSES = re.compile(r"[,;]\s|:\s|\b(?:and|but|while|whereas|versus|against|than|with)\b", re.IGNORECASE)
FAULT_NAMES = {"Camera view blocked": r"camera", "Basket jam": r"\bjam", "Oil temperature probe": r"probe"}
SILENCE = r"signal|silent|unknown|no data"
OF = r"(\d+) (?:out )?of (?:the |a )?(?:forecast (?:of )?)?(\d+)(?: forecast| expected)?(?: baskets| orders)?"
COOKED_OF = re.compile(rf"\bcooked {OF}(?: forecast| expected)?|{OF}(?: forecast| expected)?(?: were)? cooked",
                       re.IGNORECASE)


def digits(text: str) -> str:
    def value(m):
        total = part = 0
        for w in re.findall(r"[a-z]+", m.group().lower()):
            if w == "hundred":
                part = (part or 1) * 100
            elif w == "thousand":
                total, part = total + (part or 1) * 1000, 0
            elif w != "and":
                part += VALUES[w]
        return str(total + part)
    return NUMBER_WORDS.sub(value, text)


def whole(text: str) -> str:
    return re.sub(r"(?<=\d)\.0\b", "", text)


def allowed(number: str, left: str, right: str, clause: str, sentence: str, d: dict) -> set:
    """The values a figure may have, judged by the words around it. Empty when they do not say what it is."""
    s, faults = d["store"], d["faults"]
    named = [f for f in faults if re.search(FAULT_NAMES.get(f["label"], re.escape(f["label"])), sentence, re.IGNORECASE)]
    if ":" in number:
        return {f[k] for f in (named or faults) for k in ("from", "to")}
    if re.match(r"\s*(%|percent)", right):
        return {s["uptime"]}
    if re.match(r"[ -]*(more |further )?min(ute)?s?\b", right):
        if re.search(SILENCE, clause, re.IGNORECASE):
            return {s["silent_minutes"]}
        if named:
            total = re.search(r"total|in all|altogether", clause, re.IGNORECASE)
            return {f["minutes"] for f in named} | ({s["fault_minutes"]} if total else set())
        if re.search(r"longest", sentence, re.IGNORECASE):
            longest = max((f["minutes"] for f in faults), default=0)
            return {longest} if re.search(r"longest", clause, re.IGNORECASE) or clause.strip().startswith(number) else set()
        return {s["fault_minutes"]}
    if re.match(r"\s*(separate )?(faults?|stops?|stoppages?)\b", right):
        return {len(faults)}
    for near in (" ".join(right.split()[:4]), left):
        if re.search(r"\blate", near, re.IGNORECASE):
            return {s["late"]}
        if re.search(r"forecast|expected|predicted|planned|target", near, re.IGNORECASE):
            return {s["forecast"]}
    if re.search(r"cooked|basket|made|served", f"{left} {right}", re.IGNORECASE):
        return {s["baskets"]}
    return {s["uptime"]} if re.search(r"uptime", clause, re.IGNORECASE) else set()


def misplaced(text: str, d: dict) -> str:
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        for clause in CLAUSES.split(sentence):
            for m in COOKED_OF.finditer(clause):
                cooked, forecast = [g for g in m.groups() if g]
                if (int(cooked), int(forecast)) != (d["store"]["baskets"], d["store"]["forecast"]):
                    return cooked
            clause = COOKED_OF.sub("", clause)
            found = list(NUMBER.finditer(clause))
            for i, m in enumerate(found):
                left = clause[found[i - 1].end() if i else 0:m.start()]
                right = clause[m.end():found[i + 1].start() if i + 1 < len(found) else len(clause)]
                values = allowed(m.group(), left, right, clause, sentence, d)
                if m.group() not in values and not any(
                        isinstance(v, (int, float)) and ":" not in m.group() and float(m.group()) == v for v in values):
                    return m.group()
    return ""


def facts(d: dict) -> str:
    s = d["store"]
    lines = [f"Store: {s['name']}", f"Uptime while reporting: {s['uptime']} percent",
             f"Baskets cooked: {s['baskets']} of {s['forecast']} forecast",
             f"Baskets lifted late: {s['late']}", f"Minutes stopped by faults: {s['fault_minutes']}",
             f"Minutes with no signal: {s['silent_minutes']}"]
    lines += [f"Fault {f['from']} to {f['to']}: {f['label']}, {f['minutes']} minutes. Action: {f['action']}"
              for f in d["faults"]]
    return "\n".join(lines)


def problem(text: str, d: dict) -> str:
    text = whole(digits(text.replace(d["store"]["name"], "The store")))
    known = set(NUMBER.findall(whole(facts(d)))) | {str(len(d["faults"]))}
    unknown = sorted(set(NUMBER.findall(text)) - known)
    if unknown:
        return f"Model draft used numbers that are not in the data: {', '.join(unknown)}"
    vague = VAGUE.search(text)
    if vague:
        return f"Model draft gave an amount that cannot be checked: {vague.group()}"
    wrong = misplaced(text, d)
    if wrong:
        return f"Model draft did not tie the figure {wrong} to what the data says it counts"
    if CLAIMS_REPAIR.search(text):
        return "Model draft claimed a repair that the data does not record"
    if d["store"]["silent_minutes"] and "signal" not in text.lower():
        return "Model draft left out the minutes with no signal"
    return ""


def template(d: dict) -> str:
    s = d["store"]
    text = (f"{s['name']} cooked {s['baskets']} baskets against {s['forecast']} forecast, {s['late']} lifted late. "
            f"Uptime while reporting was {s['uptime']} percent, with {s['fault_minutes']} minutes stopped by faults.")
    if d["faults"]:
        worst = max(d["faults"], key=lambda f: f["minutes"])
        text += (f" Longest stop: {worst['label'].lower()} from {worst['from']}, {worst['minutes']} minutes. "
                 f"{worst['action']}")
    if s["silent_minutes"]:
        text += f" There was no signal for {s['silent_minutes']} minutes, so nothing is known about them."
    return text


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "fry-station-ops-board"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def report(d: dict, visitor: str = "", chat=gateway) -> dict:
    source = facts(d)
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            prompt = f"Facts:\n{source}\n\nNow write the report as three full sentences of plain English."
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, d)
            if not reason:
                return {"text": text, "source": label, "checked": "Every figure, in digits or words, matches what it counts in the data, and no repair is claimed"}
        except (OSError, RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            reason = "Model unavailable"
    return {"text": template(d), "source": "Standard report (no model)", "checked": reason}
