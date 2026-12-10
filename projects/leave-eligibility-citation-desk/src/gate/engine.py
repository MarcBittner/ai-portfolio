"""Read the facts, check each one against the employee's own words, apply the rules, decide who answers.

The model may only propose facts with a quote. Code verifies the quote, applies the rules and routes.
"""

from __future__ import annotations

import json
import re

from gate import llm
from gate.domain import FACTS, PROGRAMS, QUESTIONS, RULES

STATES = {"california": "CA", "new york": "NY", "texas": "TX", "ohio": "OH", "illinois": "IL", "washington": "WA", "florida": "FL", "colorado": "CO", "oregon": "OR", "georgia": "GA"}
WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
RELATIONS = {
    "spouse": "spouse", "wife": "spouse", "husband": "spouse", "son": "child", "daughter": "child", "child": "child",
    "mom": "parent", "mother": "parent", "dad": "parent", "father": "parent", "parent": "parent",
    "grandmother": "grandparent", "grandma": "grandparent", "grandfather": "grandparent", "grandpa": "grandparent",
    "sister": "sibling", "brother": "sibling", "aunt": "other", "uncle": "other", "friend": "other", "cousin": "other", "neighbor": "other",
}
REASON_WORDS = {
    "bonding": r"\b(baby|newborn|adopt\w*|foster\w*|bond\w*)\b",
    "family_care": r"\b(care for|caring for|look after|looking after|take care of)\b",
    "own_health": r"(\b(my|i'm having|i am having|i need|i have)\b[^.]{0,30}\b(surgery|treatment|chemo\w*|diagnosis|condition|recovery)\b)",
}
NUM = r"(\d[\d,]*|" + "|".join(WORDS) + r")"
HEDGE = re.compile(r"\b(about|around|roughly|maybe|i think|probably|almost|nearly|approximately|or so)\b", re.I)
NUMERIC = {"tenure_months", "hours_12mo", "hours_week", "site_headcount"}
LINES = {"tenure_months": (12, "months of service"), "hours_12mo": (1250, "hours"), "site_headcount": (50, "employees")}


def _num(s: str) -> int:
    s = s.lower().replace(",", "")
    return int(s) if s.isdigit() else WORDS[s]


def parse(message: str) -> dict:
    """The offline reader: plain patterns. It leaves a fact out when it is not sure."""
    out: dict = {}

    def put(name, value, m):
        out.setdefault(name, {"value": value, "quote": m.group(0)})

    for name, code in STATES.items():
        if m := re.search(rf"\b(?:in|from) {name}\b", message, re.I):
            put("state", code, m)
    if m := re.search(rf"\b(?:been (?:here|there|with \w+) (?:for )?|worked (?:here|there) (?:for )?|joined )(?:about |around |almost |nearly |roughly )?{NUM} (year|month)s?( ago)?", message, re.I):
        put("tenure_months", _num(m.group(1)) * (12 if m.group(2).lower() == "year" else 1), m)
    if m := re.search(r"(?:\b(?:i think|probably|maybe)\b[^.\d]{0,20})?(?:\b(?:about|around|roughly|almost|nearly) )?(\d[\d,]*) hours (?:in|over|during) the (?:last|past) (?:year|12 months)", message, re.I):
        put("hours_12mo", _num(m.group(1)), m)
    if m := re.search(r"(\d+) hours (?:a|per|each) week", message, re.I):
        put("hours_week", _num(m.group(1)), m)
    if m := re.search(r"(?:\b(?:about|around|roughly) )?(\d[\d,]*) (?:people|employees)\b", message, re.I):
        put("site_headcount", _num(m.group(1)), m)
    for reason, pat in REASON_WORDS.items():
        if m := re.search(pat, message, re.I):
            put("reason", reason, m)
    if out.get("reason", {}).get("value") == "family_care":
        who = "|".join(RELATIONS)
        if m := re.search(rf"(?:care for|caring for|look after|looking after|take care of) my ({who})\b", message, re.I):
            put("relation", RELATIONS[m.group(1).lower()], m)
    return out


def verify(message: str, name: str, value, quote: str) -> str:
    """Why a proposed fact cannot be trusted, or an empty string when the quote supports it."""
    if name not in FACTS:
        return "unknown fact"
    if not isinstance(quote, str) or not quote.strip():
        return "no quote given"
    if quote.lower() not in message.lower():
        return "the quote is not in the employee's message"
    q = quote.lower()
    if name in NUMERIC:
        if not isinstance(value, int) or isinstance(value, bool):
            return "not a whole number"
        found = [_num(x) for x in re.findall(rf"\b{NUM}\b", q)]
        if name == "tenure_months" and "year" in q:
            found = [n * 12 for n in found]
        return "" if value in found else f"the quote does not say {value}"
    if name == "state":
        return "" if any(code == value and state in q for state, code in STATES.items()) else "the quote does not name that state"
    if name == "reason":
        return "" if value in REASON_WORDS and re.search(REASON_WORDS[value], q, re.I) else "the quote does not give that reason"
    said = {RELATIONS[w] for w in re.findall(r"[a-z]+", q) if w in RELATIONS}
    return "" if value in said else "the quote names a different relative"


SYSTEM = ("Extract facts from an employee leave request. Reply with JSON only. Every fact needs a value AND a quote: the exact words copied from the message.\n"
          "Names: state (two letter code), tenure_months (integer), hours_12mo (integer), hours_week (integer), site_headcount (integer), "
          "reason (bonding, own_health or family_care), relation (spouse, child, parent, grandparent, sibling or other). Leave out anything the message does not say.\n"
          'Example message: I work in Oregon. I joined 2 years ago and need to care for my dad.\n'
          'Example reply: {"facts":{"state":{"value":"OR","quote":"in Oregon"},"tenure_months":{"value":24,"quote":"joined 2 years ago"},'
          '"reason":{"value":"family_care","quote":"care for my dad"},"relation":{"value":"parent","quote":"care for my dad"}}}')


def read_with_model(message: str, visitor: str = "") -> dict:
    try:
        r = llm.chat(SYSTEM, message, visitor, max_tokens=300)
    except llm.GatewayUnavailable as exc:
        return {"used": False, "label": f"No model answered, the offline reader was used ({exc}).", "facts": {}, "refused": []}
    label = r["label"] or r["model"] or r["tier"]
    try:
        proposed = json.loads(r["text"][r["text"].index("{"): r["text"].rindex("}") + 1])["facts"]
        items = list(proposed.items())
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"used": False, "label": f"The model ({label}) did not return usable JSON, the offline reader was used.", "facts": {}, "refused": []}
    facts, refused = {}, []
    for name, f in items:
        value, quote = (f.get("value"), f.get("quote")) if isinstance(f, dict) else (None, None)
        why = verify(message, name, value, quote)
        if why:
            refused.append({"fact": name, "value": value, "why": why})
        else:
            facts[name] = {"value": value, "quote": quote}
    return {"used": True, "label": f"Model: {label} (tier: {r['tier']})", "facts": facts, "refused": refused}


def _test(rule: str, status: str, fact: str | None, detail: str) -> dict:
    cite, text = RULES[rule]
    return {"rule": rule, "cite": cite, "text": text, "status": status, "fact": fact, "detail": detail}


def _threshold(rule, facts, name, passes) -> dict:
    if name not in facts:
        return _test(rule, "unknown", name, "Not stated.")
    v = facts[name]["value"]
    return _test(rule, "pass" if passes(v) else "fail", name, f"{FACTS[name]}: {v:,}")


def apply_rules(facts: dict, message: str = "") -> dict:
    reason = facts.get("reason", {}).get("value")
    relation = facts.get("relation", {}).get("value")
    state = facts.get("state", {}).get("value")

    def reason_test(rule, covered_relatives, own_ok, judgment_relatives=()):
        if not reason:
            return _test(rule, "unknown", "reason", "Not stated.")
        if reason == "bonding":
            return _test(rule, "pass", "reason", "Bonding with a new child.")
        if reason == "own_health":
            return _test(rule, "pass" if own_ok else "fail", "reason", "Own health.")
        if not relation:
            return _test(rule, "unknown", "relation", "The relative is not stated.")
        if relation in covered_relatives:
            return _test(rule, "pass", "relation", f"Care for a {relation}.")
        stood_in = re.search(r"\braised me\b", message, re.I)
        if "other" in judgment_relatives and (relation == "other" or stood_in):
            return _test(rule, "judgment", "relation", "Covered only if this person stood in as a parent, or is named as a designated person. A person has to decide.")
        return _test(rule, "fail", "relation", f"A {relation} is not a covered relative.")

    programs = {"fmla": [
        _threshold("fmla-tenure", facts, "tenure_months", lambda v: v >= 12),
        _threshold("fmla-hours", facts, "hours_12mo", lambda v: v >= 1250),
        _threshold("fmla-site", facts, "site_headcount", lambda v: v >= 50),
        reason_test("fmla-reason", {"spouse", "child", "parent"}, True, ("other",)),
    ]}
    if state == "CA":
        size = _threshold("cfra-size", facts, "site_headcount", lambda v: v >= 5)
        if size["status"] == "fail":
            size = {**size, "status": "unknown", "detail": "Fewer than five nearby. The company-wide count is needed."}
        programs["cfra"] = [
            _threshold("cfra-tenure", facts, "tenure_months", lambda v: v > 12),
            _threshold("cfra-hours", facts, "hours_12mo", lambda v: v >= 1250),
            size,
            reason_test("cfra-reason", {"spouse", "child", "parent", "grandparent", "sibling"}, True, ("other",)),
        ]
    if state == "NY":
        if "tenure_months" not in facts:
            tenure = _test("nypfl-tenure", "unknown", "tenure_months", "Not stated.")
        elif "hours_week" not in facts:
            tenure = _test("nypfl-tenure", "unknown", "hours_week", "Not stated.")
        elif facts["hours_week"]["value"] < 20:
            tenure = _test("nypfl-tenure", "judgment", "hours_week", "Under 20 hours a week, so days worked have to be counted from payroll.")
        else:
            months = facts["tenure_months"]["value"]
            tenure = _test("nypfl-tenure", "pass" if months >= 6 else "fail", "tenure_months", f"{months} months at {facts['hours_week']['value']} hours a week.")
        programs["nypfl"] = [tenure, reason_test("nypfl-reason", {"spouse", "child", "parent", "grandparent", "sibling"}, False)]

    out = {}
    for key, tests in programs.items():
        statuses = {t["status"] for t in tests}
        verdict = "no" if "fail" in statuses else "unknown" if "unknown" in statuses else "judgment" if "judgment" in statuses else "yes"
        out[key] = {"name": PROGRAMS[key], "verdict": verdict, "tests": tests}
    return out


def routing(facts: dict, programs: dict, conflicts: list[str]) -> list[str]:
    why = []
    if "state" not in facts:
        why.append("The work state is not stated, so state leave cannot be checked.")
    for name in conflicts:
        why.append(f"The model and the offline reader disagree on: {FACTS[name].lower()}.")
    open_programs = [p for p in programs.values() if p["verdict"] in ("unknown", "judgment")]
    for p in open_programs:
        for t in p["tests"]:
            if t["status"] == "unknown":
                why.append(f"Missing: {QUESTIONS[t['fact']]}")
            elif t["status"] == "judgment":
                why.append(t["detail"])
    for name, (line, unit) in LINES.items():
        f = facts.get(name)
        if not f or f.get("confirmed"):
            continue
        gap = abs(f["value"] - line) / line
        # A hedged number gets a wider margin: the payroll record, not memory, should settle it.
        if (HEDGE.search(f["quote"]) and gap <= 0.15) or (name == "hours_12mo" and gap <= 0.02):
            why.append(f"{f['value']:,} is close to the {line:,} {unit} line. Check the record before answering.")
    return list(dict.fromkeys(why))


def answer_text(programs: dict) -> str:
    yes = [p["name"] for p in programs.values() if p["verdict"] == "yes"]
    if yes:
        return "Based on what you told us, you qualify for: " + "; ".join(yes) + "."
    failed = [f"{p['name']}: {next(t for t in p['tests'] if t['status'] == 'fail')['text']}" for p in programs.values() if p["verdict"] == "no"]
    return "Based on what you told us, you do not qualify under the rules checked here. " + " ".join(failed) + " Your employer or state may offer other leave."


def decide(message: str, facts: dict, conflicts: list[str] | None = None) -> dict:
    programs = apply_rules(facts, message)
    why = routing(facts, programs, conflicts or [])
    return {
        "message": message, "facts": facts, "programs": programs,
        "route": "person" if why else "answer", "why": why,
        "answer": None if why else answer_text(programs),
        "eligible": sorted(k for k, p in programs.items() if p["verdict"] == "yes"),
    }


def run(message: str, use_model: bool = False, visitor: str = "") -> dict:
    facts = parse(message)
    model, conflicts = None, []
    if use_model:
        model = read_with_model(message, visitor)
        for name, f in model["facts"].items():
            if name not in facts:
                facts[name] = f
            elif facts[name]["value"] != f["value"]:
                conflicts.append(name)
    return {**decide(message, facts, conflicts), "model": model}
