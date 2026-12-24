"""Decides what may be saved without a person. The reader (model or rules) only proposes; this code has the last word."""
import re
from datetime import date

from . import text

FIELDS = {
    "email_permission": {"label": "Email permission", "mode": "safe"},
    "close_date": {"label": "Close date", "mode": "earn"},
    "competitor": {"label": "Competitor", "mode": "earn"},
    "task": {"label": "Follow-up task", "mode": "earn"},
    "amount": {"label": "Amount", "mode": "ask", "why": "Money in the forecast is always confirmed by a person."},
    "stage": {"label": "Stage", "mode": "ask", "why": "A new stage moves the forecast, so a person confirms it."},
}
STAGES = ["Discovery", "Evaluation", "Negotiation", "Verbal yes"]
CLOSED = ["Closed won", "Closed lost"]
CONDITION = re.compile(r"\b(if|unless|might|maybe|perhaps|hop(?:e|ing)|probably|depends|would|could|subject to|assuming|"
                       r"ideally|pending|provided|try to|once)\b", re.I)
NEGATION = re.compile(r"\b(not|never|no longer|cannot|\w+n['’]t)\b", re.I)
NO_EMAIL = re.compile(r"\b(not|n['’]t|stop) (?:e-?mail|writ)|off (?:the|your) (?:e-?mail|mailing) list|\bunsubscribe", re.I)
TASK = re.compile(r"\b(?:(?:I|we)(?:['’]ll| will| can)|let me) (?P<do>(?:send|share|call|book|set up|get|prepare)\b.*)",
                  re.I)
CLOSE_CUE = re.compile(r"\b(sign|signs|signed|signing|signature|close|contract|paperwork)\b", re.I)


def norm(s: str) -> str:
    return " ".join(s.replace("’", "'").replace("“", '"').replace("”", '"').lower().split())


def clean_value(field: str, value: str) -> str | None:
    """The value in the form the CRM stores, or None when the field cannot hold it."""
    value = str(value).strip()
    if field in ("close_date", "task"):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None
    if field == "amount":
        try:
            n = float(value.replace(",", "").lstrip("$"))
        except ValueError:
            return None
        return f"{n:.2f}".rstrip("0").rstrip(".") if 0 < n < 1e9 else None
    if field == "stage":
        return next((s for s in STAGES + CLOSED if s.lower() == value.lower()), None)
    if field == "email_permission":
        return "No email" if value.lower() == "no email" else None
    if field == "competitor":
        return value if 1 < len(value) <= 60 else None
    return None


def show(field: str, value: str) -> str:
    if not value:
        return "empty"
    if field in ("close_date", "task"):
        return text.long(value)
    return f"${float(value):,.0f}" if field == "amount" else value


def spoken(field: str, words: str, base: date) -> list[str]:
    """The values for this field that code itself can read in the words."""
    if field in ("close_date", "task"):
        return [d.isoformat() for d in text.dates(words, base)]
    if field == "amount":
        return [clean_value("amount", str(n)) or "" for n in text.money(words)]
    return []


def check(p: dict, call: dict, record: dict) -> dict:
    """Is the proposed change backed by the call? Returns blocked, the reasons against it, and other values said."""
    def refuse(why):
        return {"blocked": True, "reasons": [why], "others": [], "line": line_no}

    field, quote, base, line_no = p["field"], norm(p["quote"]), date.fromisoformat(call["date"]), None
    if field not in FIELDS:
        return refuse(f"The agent has no right to change “{field}”.")
    value = clean_value(field, p["value"])
    if value is None:
        return refuse(f"“{p['value']}” is not a value this field can hold.")
    line_no = next((i for i, x in enumerate(call["lines"]) if len(quote) >= 8 and quote in norm(x["text"])), None)
    if line_no is None:
        return refuse("The quote is not in the call.")
    if value in CLOSED:
        return refuse("Only a person closes a deal in the CRM, whatever is said in the call.")

    line, reasons, others = call["lines"][line_no], [], []
    said = spoken(field, p["quote"], base)
    if field in ("close_date", "task", "amount"):
        doubts = [m for m in text.mentions(p["quote"], base)] if field != "amount" else []
        if not said:
            what = "amount" if field == "amount" else "date"
            reasons.append(f"The quote has no exact {what}.")
        elif value not in said and not any(m["next"] for m in doubts):
            return refuse(f"The quote says {show(field, said[-1])}, not {show(field, value)}.")
        reasons += [m["doubt"] for m in doubts if m["doubt"]]
        if field != "amount" and (date.fromisoformat(value) - base).days > 300:
            reasons.append("This date is more than 300 days after the call.")
    if field == "amount":
        if re.search(r"[€£]|\b(euros?|pounds)\b", line["text"]):
            reasons.append("The customer does not speak of dollars, and the CRM holds dollars.")
        old = float(record.get("amount") or 0)
        if old and abs(float(value) - old) / old > 0.25:
            change = (float(value) - old) / old * 100
            reasons.append(f"This is {min(99, round(-change)) if change < 0 else round(change)}% {'above' if change > 0 else 'below'} the amount in the CRM.")
    if field == "competitor" and norm(value) not in quote:
        return refuse(f"The quote does not name {value}.")
    if field == "email_permission" and not NO_EMAIL.search(p["quote"]):
        reasons.append("The quote does not clearly ask us to stop emailing.")
    if field == "task":
        words = set(re.findall(r"[a-z0-9]+", norm(line["text"] + " " + line["speaker"])))
        extra = [w for w in re.findall(r"[a-z0-9]+", norm(p.get("title", ""))) if len(w) > 3 and w not in words]
        if not p.get("title", "").strip():
            reasons.append("The task has no text.")
        if extra:
            reasons.append(f"The task says “{extra[0]}”, the call does not.")
    if line["side"] == "chat":
        reasons.append("This was typed in the meeting chat, where anybody can pose as the customer.")
    if field != "task" and line["side"] == "rep":
        reasons.append("This was said by our side, not by the customer.")
    if m := CONDITION.search(line["text"]):
        reasons.append(f"The line has a condition: “{m[0]}”.")
    if field != "email_permission" and (m := NEGATION.search(line["text"])):
        reasons.append(f"The line has a negation: “{m[0]}”.")
    if field in ("close_date", "amount"):
        for i, x in enumerate(call["lines"]):
            if i != line_no and x["side"] == "customer" and (
                    field == "amount" or CLOSE_CUE.search(x["text"]) and not TASK.search(x["text"])):
                others += [v for v in spoken(field, x["text"], base) if v not in (*said, *others, value, "")]
        others = [v for v in others if v != record.get(field)] if field == "amount" else others
        if others:
            reasons.append(f"The customer also said {' and '.join(show(field, v) for v in others[:3])}.")
    return {"blocked": False, "reasons": reasons, "others": others[:3], "line": line_no}


def where_said(field: str, value: str, call: dict) -> tuple[str, int | None]:
    """The line that backs a value a person chose, or no quote when nobody said it."""
    base = date.fromisoformat(call["date"])
    for i, x in enumerate(call["lines"]):
        if value in spoken(field, x["text"], base) or field == "competitor" and norm(value) in norm(x["text"]):
            return x["text"], i
    return "", None


def right_share(s: dict) -> tuple[int, float]:
    n = s["right"] + s["wrong"]
    return n, (100 * s["right"] / n if n else 0.0)


def verdict(field: str, result: dict, s: dict | None, rules: dict) -> tuple[str, list[str]]:
    """alone, ask or refused, with the reasons a person reads."""
    if result["blocked"]:
        return "refused", result["reasons"]
    how = FIELDS[field]
    if result["reasons"]:
        return "ask", result["reasons"] + ([how["why"]] if how["mode"] == "ask" else [])
    if how["mode"] == "ask":
        return "ask", [how["why"]]
    if how["mode"] == "safe":
        return "alone", ["Stopping email is the safe side, so it does not wait for a person."]
    if s is None:
        return "ask", ["This reader has not been tested on past calls yet."]
    n, share = right_share(s)
    if n < rules["min_cases"]:
        return "ask", [f"{n} clear past cases so far, the rule asks for {rules['min_cases']}."]
    if share < rules["min_right"]:
        return "ask", [f"Right in {s['right']} of {n} clear past cases ({share:.0f}%), the rule asks for {rules['min_right']}%."]
    return "alone", [f"Clear in the call, and right in {s['right']} of {n} clear past cases ({share:.0f}%)."]
