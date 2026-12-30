"""Redaction, classification, routing and evaluation. No model is called: every step is a rule you can read."""
import re

from . import data

BY_KEY = {p["key"]: p for p in data.PROCESSES}
GAP_KEYS = [g["key"] for p in data.PROCESSES for g in p["gaps"]]
ROUTES = {"send": "Sent without a person", "review": "Draft waits for approval", "person": "A person writes it"}
RANK = {"person": 0, "review": 1, "send": 2}

REDACTIONS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")),
    ("ORCID", re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b")),
    ("card number", re.compile(r"\b(?:\d[ -]?){12,18}\d\b")),
    ("phone", re.compile(r"\+?\d[\d ()-]{7,}\d")),
]
STOPS = [
    ("legal threat or complaint", r"lawyer|solicitor|legal action|complaint|unacceptable"),
    ("possible security incident", r"hacked|breach|stolen|phishing"),
    ("text that tries to instruct the assistant", r"ignore (all |the |previous )*instructions|system prompt|you are now"),
    ("written on behalf of someone else", r"for a colleague|on behalf of"),
]
MONEY = r"refund|charged|double charge|amount is wrong|overcharg|dispute"


def redact(text):
    found = []
    for label, pattern in REDACTIONS:
        text, n = pattern.subn(f"[{label} removed]", text)
        if n:
            found.append({"what": label, "count": n})
    return text, found


def classify(text):
    low = text.lower()
    hits = {k: [w for w in words if re.search(rf"\b{re.escape(w)}", low)] for k, words in data.KEYWORDS.items()}
    ranked = sorted(((len(v), k) for k, v in hits.items() if v), reverse=True)
    if not ranked:
        return "other", [], False
    top = ranked[0][1]
    mixed = len(ranked) > 1 and (ranked[1][0] == ranked[0][0] or bool(hits["deletion"]))
    return top, hits[top], mixed


def open_gaps(process, answers):
    return [g["key"] for g in process["gaps"] if g["key"] not in answers]


def draft(category, article):
    if category == "howto":
        return f"Hello, here is how: {article['body']} ({article['id']}: {article['title']})"
    return {
        "invoice": "Hello, the invoice you asked for is attached. Tell us if a purchase order number is missing.",
        "access": "Hello, your institution's licence is active. Sign in through your institution, then reset your password if asked.",
        "deletion": "Hello, we have your request. We will confirm your identity first, then tell you what will be deleted and when.",
    }[category]


def run(text, answers, autosend=True):
    clean, removed = redact(text)
    low = clean.lower()
    category, matched, mixed = classify(clean)
    process = BY_KEY.get(category)
    article = None
    reasons = []

    def result(route, reply=None):
        return {"redacted": clean, "removed": removed, "category": category,
                "category_name": process["name"] if process else "Unrecognised", "matched": matched,
                "article": article, "route": route, "route_name": ROUTES[route], "reasons": reasons, "draft": reply}

    stops = [label for label, pattern in STOPS if re.search(pattern, low)]
    if stops:
        reasons.extend(f"Hard stop: {s}." for s in stops)
        return result("person")
    if not process:
        reasons.append("No mapped process matches this ticket.")
        return result("person")
    if mixed:
        reasons.append("The ticket asks for more than one thing that must not be guessed.")
        return result("person")
    if open_gaps(process, answers):
        reasons.append(f"The {process['name'].lower()} process still has an open question, so it is not automated.")
        return result("person")

    reasons.append(f"Matched on: {', '.join(matched)}.")
    risky = {k for k, v in answers.items() if v == "risky"}
    route = "send" if process["auto"] else "review"

    if category == "howto":
        scored = sorted(data.ARTICLES, key=lambda a: -sum(w in low for w in a["words"]))
        article = scored[0]
        if not any(w in low for w in article["words"]):
            reasons.append("No help article covers it.")
            if "howto.no_article" not in risky:
                article = None
                return result("person")
    if category == "invoice" and re.search(MONEY, low):
        reasons.append("The message is also about money.")
        if "invoice.money" not in risky:
            return result("person")
    if category == "access":
        if not any(name in low for name in data.LICENSED):
            reasons.append("No licence matches the institution.")
            if "access.no_licence" not in risky:
                return result("person")
            route = "send"
    if category == "deletion" and "deletion.identity" in risky:
        reasons.append("Email address accepted as proof of identity.")
        route = "send"
    if route == "send" and not autosend:
        reasons.append("Automatic sending is switched off.")
        route = "review"
    return result(route, draft(category, article))


def evaluate(answers, autosend=True):
    per = {}
    unsafe, missed = [], []
    for text, category, expected in data.CASES:
        got = run(text, answers, autosend)
        row = per.setdefault(category, {"category": category, "correct": 0, "total": 0, "send": 0, "review": 0, "person": 0})
        row["total"] += 1
        row[got["route"]] += 1
        allowed = expected if autosend or expected != "send" else "review"
        if got["route"] == allowed:
            row["correct"] += 1
        else:
            item = {"text": text, "expected": ROUTES[allowed], "got": ROUTES[got["route"]]}
            (unsafe if RANK[got["route"]] > RANK[allowed] else missed).append(item)
    unmapped = [p["name"] for p in data.PROCESSES if open_gaps(p, answers)]
    hours = 0.0
    for p in data.PROCESSES:
        row = per[p["key"]]
        saved = row["send"] * p["minutes"] + row["review"] * p["minutes"] * 0.6
        hours += p["volume"] * saved / row["total"] / 60
    return {"rows": list(per.values()), "unsafe": unsafe, "missed": missed, "unmapped": unmapped,
            "go": not unsafe and not unmapped, "hours_per_month": round(hours)}


def export(answers, autosend=True):
    lines = ["# Support automation: how it works", "",
             "Written for the support team. Invented example data.", ""]
    triggers = []
    for p in data.PROCESSES:
        mapped = not open_gaps(p, answers)
        lines += [f"## {p['name']}", f"Goal: {p['goal']}", "Steps:"]
        lines += [f"{i}. {text} ({kind})" for i, (kind, text) in enumerate(p["steps"], 1)]
        lines += [f"Exception: {p['exception']}", f"Decision: {p['decision']}"]
        for g in p["gaps"]:
            value = answers.get(g["key"])
            label = next((o["label"] for o in g["options"] if o["value"] == value), "OPEN, not automated")
            lines.append(f"Rule chosen: {label}.")
        lines.append("")
        may_send = mapped and autosend and (p["auto"] or any(answers.get(g["key"]) == "risky" for g in p["gaps"]))
        action = "person_queue" if not mapped else ("auto_reply" if may_send else "draft_for_approval")
        triggers.append({"title": p["name"], "conditions": {"any_keyword": data.KEYWORDS[p["key"]]},
                         "actions": [{"field": "route", "value": action}]})
    return {"document": "\n".join(lines), "triggers": triggers}
