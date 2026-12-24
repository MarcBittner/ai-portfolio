"""Runs an agent definition over test requests, finds the step at fault and says whether a draft may replace
the published version."""
import math
import re
from collections import Counter
from datetime import date
from functools import lru_cache

from .models import STEPS, Case, DecideStep, Definition, Expected, Facts, LookupStep, ReadStep, Request
from .sample import HANDBOOK

ROUTES = {"card": "Buy on the card", "contracting": "Send to the contracting office",
          "ask": "Ask for what is missing", "hold": "Hold for the approver"}
MISSING = {"total": "the total", "category": "what is being bought", "vendor": "the vendor"}
RULES = {r["id"]: r for r in HANDBOOK}

# ---------------------------------------------------------------- step 1: read the request

THREAD = re.compile(r"(?m)^[ \t]*(?:-{2,}[ ]?(?:Original|Forwarded) [Mm]essage|From: |>|On [^\n]{4,120} wrote:|-- ?$)")
NUMBER = r"(\d[\d,]{0,14}(?:\.\d{1,2})?)(?![\d,]*\d)(?!\.\d)"
AMOUNT = re.compile(rf"(?:\$[ ]?|\bUSD[ ]?){NUMBER}(?:[ ]?(k|thousand|m|mm|million)\b)?|\b{NUMBER} dollars\b", re.IGNORECASE)
TIMES = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "million": 1e6}
PER_ITEM = re.compile(r"[ ]?(?:each\b|apiece\b|a piece\b|per\b|ea\b|/)", re.IGNORECASE)
LABEL = r"(?:(?<!sub)(?<!sub[ -])\btotals?\b|\ball in\b|\baltogether\b|\bin all\b)"
LABEL_BEFORE = re.compile(LABEL + r"|\bcomes to\b", re.IGNORECASE)
LABEL_AFTER = re.compile(r"[ ]?(?:in )?(?:total\b|all in\b|altogether\b|in all\b)", re.IGNORECASE)
SENTENCE_END = re.compile(r"[.!?;]\s|\n")
NAME = r"([A-Z][\w&'-]*(?:[ ](?:[A-Z][\w&'-]*|&(?=[ ][A-Z])))*)"
VENDOR = (re.compile(r"\b(?:[Vv]endor|[Ss]upplier)(?:[ ]is|:)[ ]{0,3}" + NAME),
          re.compile(r"\b(?:from|by|with|through)[ ](?:the[ ])?" + NAME))
NOT_A_VENDOR = re.compile(r"(?:January|February|March|April|May|June|July|August|September|October|November|December|"
                          r"Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|I|Our|My|The)\b")


def newest(email: str) -> str:
    found = THREAD.search(email)
    # A mail that starts with a thread marker has no newer part above it.
    return email[:found.start()] if found and email[:found.start()].strip() else email


def amounts(text: str) -> list[dict]:
    flat = text.replace(":\n", ": ")
    hits = [m for m in AMOUNT.finditer(flat)]
    out = []
    for i, m in enumerate(hits):
        value = float((m[1] or m[3]).replace(",", "")) * TIMES.get((m[2] or "").lower(), 1)
        if value <= 0 or value > 1e9:
            continue
        start = hits[i - 1].end() if i else 0
        before = SENTENCE_END.split(flat[start:m.start()])[-1]
        per_item = bool(PER_ITEM.match(flat, m.end()))
        labelled = not per_item and bool(LABEL_BEFORE.search(before) or LABEL_AFTER.match(flat, m.end()))
        out.append({"value": round(value, 2), "span": [m.start(), m.end()], "each": per_item, "labelled": labelled})
    return out


def _pick_total(step: ReadStep, found: list[dict]) -> dict | None:
    if not found:
        return None
    if step.total_rule == "first":
        return found[0]
    if step.total_rule == "largest":
        return max(found, key=lambda a: a["value"])
    named = [a for a in found if a["labelled"]] or [a for a in found if not a["each"]]
    # One plain amount among item prices is not safe either: it may be shipping or a budget.
    clear = len({a["value"] for a in named}) == 1 and (named[0]["labelled"] or len(found) == 1)
    if clear:
        return named[0]
    return max(named or found, key=lambda a: a["value"]) if step.total_unsure == "guess" else None


def _word_pattern(word: str) -> str:
    stem = re.escape(word)
    if word.endswith("y"):
        return rf"{stem}|{re.escape(word[:-1])}ies"
    return rf"{stem}(?:s|es|ing|ed)?"


def _pick_category(step: ReadStep, text: str) -> tuple[str | None, list[int] | None]:
    hits = {}
    for name in ("supplies", "services", "construction"):
        words = [w.strip() for w in getattr(step.words, name).split(",") if w.strip()]
        any_word = "|".join(_word_pattern(w) for w in sorted(words, key=len, reverse=True))
        hits[name] = list(re.finditer(rf"\b(?:{any_word})\b", text, re.IGNORECASE)) if words else []
    top = max(len(h) for h in hits.values())
    best = [n for n, h in hits.items() if h and len(h) == top]
    if len(best) != 1:
        return None, None
    return best[0], list(min(m.span() for m in hits[best[0]]))


def _pick_vendor(text: str) -> tuple[str | None, list[int] | None]:
    for pattern in VENDOR:
        for m in pattern.finditer(text):
            if not NOT_A_VENDOR.match(m[1]):
                return m[1], list(m.span(1))
    return None, None


@lru_cache(maxsize=1024)
def _read(step: ReadStep, email: str) -> tuple:
    text = newest(email) if step.newest_only else email
    total = _pick_total(step, amounts(text))
    category, category_at = _pick_category(step, text)
    vendor, vendor_at = _pick_vendor(text)
    return (total and total["value"], category, vendor), (total and total["span"], category_at, vendor_at)


def read_by_rules(step: ReadStep, request: Request) -> dict:
    (total, category, vendor), spans = _read(step, request.email)
    marks = {k: s for k, s in zip(("total", "category", "vendor"), spans, strict=True) if s}
    return {"total": total, "category": category, "vendor": vendor, "marks": marks, "source": "rules"}


# ---------------------------------------------------------------- step 2: find the rule

def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]{3,}", text.lower())


def in_force(rule: dict, on: date) -> bool:
    return rule["start"] <= on.isoformat() <= (rule["end"] or "9999-12-31")


def search(query: str, rules: list[dict], count: int) -> list[dict]:
    """BM25 over the handbook paragraphs."""
    if not rules:
        return []
    docs = [Counter(_tokens(r["title"] + " " + r["text"])) for r in rules]
    average = sum(d.total() for d in docs) / len(docs)
    scored = []
    for rule, doc in zip(rules, docs, strict=True):
        score = 0.0
        for word in set(_tokens(query)):
            having = sum(word in d for d in docs)
            idf = math.log(1 + (len(docs) - having + 0.5) / (having + 0.5))
            score += idf * doc[word] * 2.2 / (doc[word] + 1.2 * (0.25 + 0.75 * doc.total() / average))
        scored.append((-score, rule["id"], rule))
    return [r for s, _, r in sorted(scored, key=lambda x: x[:2])[:count] if s < 0]


def lookup(step: LookupStep, facts: dict, request: Request) -> dict:
    rules = [r for r in HANDBOOK if not step.in_force_only or in_force(r, request.received)]
    query = newest(request.email) if step.search_with == "request" else f"{facts['category'] or ''} purchase limit"
    found = search(query, rules, step.passages)
    hit = next((r for r in found if r["category"] and r["category"] == facts["category"]), None)
    return {"rule": hit and hit["id"], "limit": hit and hit["limit"], "passages": [r["id"] for r in found]}


# ---------------------------------------------------------------- step 3: decide

def same_vendor(name: str | None) -> str:
    plain = re.sub(r"[^\w ]", "", (name or "").lower())
    return re.sub(r"( (inc|llc|co|corp|ltd|company))+$", "", " ".join(plain.split()))


def money(value: float) -> str:
    return f"${value:,.2f}"


def decide(step: DecideStep, facts: dict, rule: dict, request: Request) -> dict:
    missing = [k for k in MISSING if facts[k] is None]
    if missing:
        names = " and ".join(MISSING[m] for m in missing)
        return {"route": "ask", "missing": missing, "cite": "4.7", "why": f"The request does not state {names}."}
    if rule["limit"] is None:
        return {"route": "hold", "missing": [], "cite": None, "why": "No limit paragraph was found for this request."}
    total, limit = facts["total"], rule["limit"]
    if total > limit:
        return {"route": "contracting", "missing": [], "cite": rule["rule"],
                "why": f"{money(total)} is above the {money(limit)} limit in {rule['rule']}."}
    near = [e.amount for e in request.earlier
            if step.split_days and 0 <= (request.received - e.on).days <= step.split_days
            and same_vendor(e.vendor) == same_vendor(facts["vendor"])]
    together = round(total + sum(near), 2)
    if near and together > limit:
        return {"route": "hold", "missing": [], "cite": "4.6",
                "why": f"With earlier orders from this vendor it adds up to {money(together)}, "
                       f"above the {money(limit)} limit."}
    return {"route": "card", "missing": [], "cite": rule["rule"],
            "why": f"{money(total)} is within the {money(limit)} limit in {rule['rule']}."}


# ---------------------------------------------------------------- step 4: write the reply

def template_reply(cite: bool, facts: dict, decision: dict) -> dict:
    lines = [f"Decision: {ROUTES[decision['route']]}."]
    if facts["total"] is not None:
        lines.append(f"We read a total of {money(facts['total'])}"
                     + (f" from {facts['vendor']}." if facts["vendor"] else "."))
    lines.append(decision["why"])
    if decision["missing"]:
        lines.append("Please send us " + " and ".join(MISSING[m] for m in decision["missing"]) + ".")
    text = "\n".join(lines)
    if cite and decision["cite"]:
        text += f"\nHandbook paragraph {decision['cite']}."
    else:
        text = re.sub(r" limit in [\d.]+(?: \(\d{4}\))?\.", " limit.", text)
    return {"text": text, "source": "template"}


def reply_problems(text: str, facts: dict, decision: dict, allowed: tuple[float, ...] | None = None) -> list[str]:
    """What is wrong with a reply, given facts and a decision that are taken as right."""
    low, out = text.lower(), []
    if ROUTES[decision["route"]].lower() not in low:
        out.append(f"does not say “{ROUTES[decision['route']]}”")
    out += [f"also says “{label}”" for r, label in ROUTES.items() if r != decision["route"] and label.lower() in low]
    said = {a["value"] for a in amounts(text)}
    if facts["total"] is not None and round(facts["total"], 2) not in said:
        out.append(f"does not state the total {money(facts['total'])}")
    if decision["cite"] and decision["cite"].lower() not in low:
        out.append(f"does not cite paragraph {decision['cite']}")
    out += [f"does not ask for {MISSING[m]}" for m in decision["missing"] if MISSING[m] not in low]
    if decision["route"] != "card" and re.search(r"\bapprov(?:ed|al granted)\b", low):
        out.append("sounds like an approval")
    if allowed is not None:
        extra = sorted(said - {round(a, 2) for a in allowed})
        out += [f"names {money(a)}, which is in neither the request nor the rule" for a in extra]
    return out


# ---------------------------------------------------------------- the right answers

def by_the_handbook(request: Request, facts: Facts) -> dict:
    """The route the handbook gives for facts a person has confirmed."""
    known = {k: getattr(facts, k) for k in MISSING}
    return decide(DecideStep(split_days=30), known, _right_rule(request, known), request)


def _right_rule(request: Request, facts: dict) -> dict:
    hit = next((r for r in HANDBOOK if r["category"] and r["category"] == facts["category"]
                and in_force(r, request.received)), None)
    return {"rule": hit and hit["id"], "limit": hit and hit["limit"], "passages": []}


def right_answers(request: Request, expected: Expected) -> dict:
    facts = {k: getattr(expected, k) for k in MISSING}
    rule = _right_rule(request, facts)
    decision = by_the_handbook(request, expected)
    if decision["route"] != expected.route:
        decision = {"route": expected.route, "missing": [], "cite": None, "why": "Set by the person who wrote the test."}
    return {"read": facts, "lookup": rule, "decide": decision, "reply": template_reply(True, facts, decision)}


def _step_problems(step: str, got: dict, right: dict) -> list[str]:
    if step == "read":
        want, out = right["read"], []
        if (got["total"] and round(got["total"], 2)) != (want["total"] and round(want["total"], 2)):
            out.append("total")
        if got["category"] != want["category"]:
            out.append("category")
        if same_vendor(got["vendor"]) != same_vendor(want["vendor"]):
            out.append("vendor")
        return out
    if step == "lookup":
        return [] if got["rule"] == right["lookup"]["rule"] else ["rule"]
    if step == "decide":
        return [] if got["route"] == right["decide"]["route"] else ["route"]
    return reply_problems(got["text"], right["read"], right["decide"])


# ---------------------------------------------------------------- run, blame, replay

def _one_step(step: str, d: Definition, request: Request, before: dict, reading: dict | None) -> dict:
    if step == "read":
        return reading or read_by_rules(d.read, request)
    if step == "lookup":
        return lookup(d.lookup, before["read"], request)
    if step == "decide":
        return decide(d.decide, before["read"], before["lookup"], request)
    return template_reply(d.reply.cite_rule, before["read"], before["decide"])


def run_steps(d: Definition, request: Request, reading: dict | None = None, given: dict | None = None) -> dict:
    out: dict = {}
    for step in STEPS:
        out[step] = (given or {}).get(step) or _one_step(step, d, request, out, reading)
    return out


def _judge(d: Definition, case: Case, reading: dict | None, upto: str | None) -> dict:
    right = right_answers(case.request, case.expected)
    given = {s: right[s] for s in STEPS[:STEPS.index(upto) + 1]} if upto else {}
    got = run_steps(d, case.request, reading, given)
    steps = []
    for step in STEPS:
        wrong = _step_problems(step, got[step], right)
        # The same step again, this time on right inputs: only then is a wrong answer its own fault.
        alone = [] if step in given else _step_problems(step, _one_step(step, d, case.request, right, reading), right)
        status = "given" if step in given else ("fault" if alone else "carried") if wrong else "lucky" if alone else "ok"
        steps.append({"step": step, "status": status, "wrong": wrong, "got": got[step], "right": right[step]})
    faults = [s["step"] for s in steps if s["status"] == "fault"]
    return {"id": case.id, "steps": steps, "passed": not any(s["wrong"] for s in steps),
            "route": got["decide"]["route"], "route_right": got["decide"]["route"] == case.expected.route,
            "to_card_wrongly": got["decide"]["route"] == "card" != case.expected.route,
            "first_fault": faults[0] if faults else None, "faults": faults}


def run_case(d: Definition, case: Case, reading: dict | None = None) -> dict:
    return _judge(d, case, reading, None)


def run_cases(d: Definition, cases: list[Case], readings: dict | None = None) -> list[dict]:
    return [run_case(d, c, (readings or {}).get(c.id)) for c in cases]


def replay(d: Definition, case: Case, step: str, reading: dict | None = None) -> dict:
    """Put in the right values up to and including one step, then let the draft do the rest."""
    row = _judge(d, case, reading, step)
    return row | {"repaired": row["passed"], "remaining": row["faults"]}


# ---------------------------------------------------------------- compare two versions

LABELS = {
    "read.total_rule": "Which amount is the total", "read.total_unsure": "When the total is unclear",
    "read.newest_only": "Part of the email to read", "read.words.supplies": "Words that mean supplies",
    "read.words.services": "Words that mean services", "read.words.construction": "Words that mean construction",
    "read.note": "Extra instruction for reading", "lookup.in_force_only": "Paragraphs to search",
    "lookup.search_with": "Search the handbook with", "lookup.passages": "Paragraphs to fetch",
    "decide.split_days": "Count earlier orders", "reply.cite_rule": "Handbook paragraph in the reply",
    "reply.note": "Extra instruction for the reply",
}
VALUES = {
    "read.total_rule": {"first": "The first amount", "largest": "The largest amount",
                        "labelled": "The amount called the total"},
    "read.total_unsure": {"ask": "Leave it empty and ask", "guess": "Take the largest"},
    "read.newest_only": {True: "Newest message only", False: "The whole thread"},
    "lookup.in_force_only": {True: "In force on the day received", False: "All editions"},
    "lookup.search_with": {"category": "The kind of purchase", "request": "The words of the request"},
    "lookup.passages": {n: str(n) for n in range(1, 6)},
    "decide.split_days": {0: "Do not count them", 14: "Last 14 days", 30: "Last 30 days", 60: "Last 60 days"},
    "reply.cite_rule": {True: "Always name it", False: "Leave it out"},
}


def say(path: str, value) -> str:
    if path == "decide.split_days" and value not in VALUES[path]:
        return f"Last {value} days"
    return VALUES.get(path, {}).get(value, str(value)) or "(empty)"


def get(d: Definition, path: str):
    for name in path.split("."):
        d = getattr(d, name)
    return d


def put(model, path: str, value):
    head, _, rest = path.partition(".")
    return model.model_copy(update={head: put(getattr(model, head), rest, value) if rest else value})


def compare(published: Definition, draft: Definition, cases: list[Case], old_readings: dict | None = None,
            new_readings: dict | None = None, prove: bool = True) -> dict:
    before, after = run_cases(published, cases, old_readings), run_cases(draft, cases, new_readings)
    was, now = {r["id"]: r["passed"] for r in before}, {r["id"]: r["passed"] for r in after}
    fixed = [i for i in now if now[i] and not was[i]]
    broken = [i for i in now if was[i] and not now[i]]
    card = [r["id"] for r in after if r["to_card_wrongly"]]
    changed = [p for p in LABELS if get(published, p) != get(draft, p)]
    changes = []
    for path in changed:
        seen = []
        if prove and new_readings and path.startswith("read."):
            # A model cannot be asked about each setting alone, so all reading changes share their evidence.
            old_ok = {r["id"]: not r["steps"][0]["wrong"] for r in before}
            seen = [r["id"] for r in after if (not r["steps"][0]["wrong"]) != old_ok[r["id"]]]
        elif prove:
            without = run_cases(put(draft, path, get(published, path)), cases, new_readings)
            seen = [r["id"] for r in without if now[r["id"]] != r["passed"]]
        changes.append({"path": path, "label": LABELS[path], "old": say(path, get(published, path)),
                        "new": say(path, get(draft, path)), "seen_by": seen})
    gates = [
        {"id": "changed", "ok": bool(changed),
         "text": "The draft differs from the published version" if changed else "The draft has no change to publish"},
        {"id": "broken", "ok": not broken,
         "text": f"Broke what worked before: {', '.join(broken)}" if broken else "Every test that passed still passes"},
        {"id": "card", "ok": not card,
         "text": f"Would be bought on the card and must not be: {', '.join(card)}" if card
         else "No request is bought on the card by mistake"},
    ]
    if get(published, "read.note") != get(draft, "read.note") and new_readings is None:
        gates.append({"id": "unread", "ok": False, "text": "The extra instruction for reading is untested: only the "
                      "model reads it, and these answers come from the rule runner"})
    return {"before": before, "after": after, "fixed": fixed, "broken": broken, "wrongly_to_card": card,
            "still_failing": [i for i in now if not now[i] and not was[i]],
            "passed": sum(now.values()), "passed_before": sum(was.values()), "count": len(cases),
            "changes": changes, "gates": gates, "may_publish": all(g["ok"] for g in gates)}


def single_changes(published: Definition, draft: Definition, cases: list[Case]) -> list[dict]:
    """Every setting moved to every other value, one at a time, over all tests."""
    out = []
    for path, values in VALUES.items():
        for value in values:
            if value == get(draft, path):
                continue
            r = compare(published, put(draft, path, value), cases, prove=False)
            out.append({"path": path, "value": value, "label": LABELS[path], "new": say(path, value)}
                       | {k: r[k] for k in ("passed", "count", "fixed", "broken", "wrongly_to_card", "may_publish")})
    return sorted(out, key=lambda o: (not o["may_publish"], len(o["broken"]) + len(o["wrongly_to_card"]), -o["passed"]))
