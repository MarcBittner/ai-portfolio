"""One message in, one form out. The AI only reports what the message says; every decision is code."""
import hashlib
import json
import pathlib
import re
from datetime import date, datetime, timedelta

from . import dates
from .masking import mask, unmask

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
COLLEAGUE = "Jordan Ellis"  # invented
REASONS = {"not_recognized": "Does not recognize it", "charged_twice": "Charged twice (an error, not unauthorized)",
           "wrong_amount": "Wrong amount (an error, not unauthorized)", "other": "Goods or service problem"}
CARD_STATUS = {"has": "Has the card", "lost": "Lost or stolen", "not said": "Not said"}
UNKNOWN = "to be confirmed"
MONTHS = {m: i % 12 + 1 for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec ene feb mar abr may jun jul ago sep oct nov dic".split())}
WEEKDAYS = {w: i % 7 for i, w in enumerate(
    "monday tuesday wednesday thursday friday saturday sunday lunes martes miércoles jueves viernes sábado "
    "domingo".split())}


def recorded():
    return json.loads((DATA / "answers.json").read_text())


def answer_for(masked):
    return recorded()["answers"][hashlib.sha256(masked.encode()).hexdigest()]


def parse_amount(words):
    m = re.search(r"\d{1,3}(?:,\d{3})+(?:\.\d\d)?|\d+,\d\d(?!\d)|\d+(?:\.\d{1,2})?", words)
    if not m:
        return None
    text = m.group()
    text = text.replace(",", ".") if re.fullmatch(r"\d+,\d\d", text) else text.replace(",", "")
    return f"{float(text):.2f}"


def _past(year, month, day, received):
    try:
        found = date(year, month, day)
        return found if found <= received else date(year - 1, month, day)
    except ValueError:
        return None


def parse_date(words, received):
    low = words.lower()
    if m := re.search(r"\b(\d{1,2})/(\d{1,2})\b", low):
        return _past(received.year, int(m[1]), int(m[2]), received)
    for pattern, day_group, month_group in ((r"\b([a-záéíóú]{3,})\.? (\d{1,2})(?:st|nd|rd|th)?\b", 2, 1),
                                            (r"\b(\d{1,2}) de ([a-z]{3,})", 1, 2),
                                            (r"\b(\d{1,2})(?:st|nd|rd|th)? (?:of )?([a-z]{3,})", 1, 2)):
        for m in re.finditer(pattern, low):
            if month := MONTHS.get(m[month_group][:3]):
                return _past(received.year, month, int(m[day_group]), received)
    for word, back in (("anteayer", 2), ("yesterday", 1), ("ayer", 1), ("today", 0), ("hoy", 0)):
        if re.search(rf"\b{word}\b", low):
            return received - timedelta(days=back)
    for word, weekday in WEEKDAYS.items():
        if re.search(rf"\b{word}\b", low):
            return received - timedelta(days=(received.weekday() - weekday - 1) % 7 + 1)
    return None


def _words(name):
    return re.findall(r"[a-z0-9]+", name.lower())


def same_shop(said, statement_name):
    a, b = _words(said), _words(statement_name)
    joined_a, joined_b = "".join(a), "".join(b)
    if len(joined_a) >= 3 and (joined_a in joined_b or joined_b in joined_a):
        return True
    generic = {"shop", "store", "online", "charge", "company", "group"}
    return any(len(w) >= 4 and w not in generic for w in set(a) & set(b))


def find_charges(charges, shop, amount, when):
    """The charges that fit everything the member wrote. Nothing to go on means all of them."""
    fits = charges
    if amount:
        fits = [c for c in fits if c["amount"] == amount]
    if shop:
        if re.search(r"\b(atm|cajero)\b", shop.lower()):
            fits = [c for c in fits if c["channel"] == "atm"]
        else:
            fits = [c for c in fits if any(same_shop(shop, n) for n in [c["name"], *c["known_as"]])]
    if when:
        for slack in (0, 1):
            near = [c for c in fits if abs((date.fromisoformat(c["date"]) - when).days) <= slack]
            if near:
                return near
        return []
    return fits if shop or amount else charges


def _checked(ai, seen):
    """Keep a value only if its words stand in the message letter by letter."""
    out = {}
    for key in ("problem", "shop", "amount", "date", "card", "shared_card", "writer"):
        item = ai.get(key) or {}
        words = str(item.get("words") or "")
        value = str(item.get("value") or "not said")
        found = bool(words) and words in seen
        # A value that sends the case to a person is kept even unproven; one that spares a person is not.
        cautious = (key, value) in (("shared_card", "yes"), ("writer", "someone else"), ("card", "lost"))
        if not found and not cautious:
            words, value = "", "member" if key == "writer" else "not said"
        out[key] = {"value": value, "words": words if found else ""}
    return out


def _day(d):
    return f"{d.strftime('%B')} {d.day}"


def _money(amount):
    return f"${float(amount):,.2f}"


def run(case, ai=None):
    seen, table = mask(case["text"], case["accounts"], case["member_number"])
    ai = ai or answer_for(seen)
    stamp = datetime.fromisoformat(case["received"])
    received = stamp.date()
    opened_at = stamp.strftime("%I:%M %p").lstrip("0")
    she = case.get("pronoun") == "she"
    who = "she" if she else "the member"
    result = {"id": case["id"], "message": case["text"], "seen_by_ai": seen, "tags": sorted(table),
              "opened_at": opened_at, "received": case["received"], "due": None, "final": None, "opened": False,
              "charge": None, "problem": None, "card": None, "ask": None, "question": None, "reasons": [],
              "notes": [], "fields": [], "way": "no_dispute"}
    got = _checked(ai, seen)
    def hers(key):
        return unmask(got[key]["words"], table)

    problem = got["problem"]["value"] if got["problem"]["value"] in REASONS else None
    card = got["card"]["value"] if got["card"]["value"] in CARD_STATUS else "not said"
    shop = hers("shop") and (got["shop"]["value"] if got["shop"]["value"] in seen else hers("shop"))
    amount = parse_amount(hers("amount"))
    when = parse_date(hers("date"), received)
    fits = find_charges(case["charges"], shop, amount, when)
    # The AI's label alone never drops a message that gives a reason or names a charge on the account.
    if ai.get("about") != "dispute" and not problem and not ((shop or amount) and fits):
        result["sentence"] = "Not a dispute: no form is made. The message goes to the usual member service queue."
        return result
    charge = fits[0] if len(fits) == 1 else None
    if (problem == "charged_twice" and len(fits) == 2
            and len({(c["name"], c["amount"], c["date"]) for c in fits}) == 1):
        charge = fits[1]
    accounts = {a["id"]: a for a in case["accounts"]}
    debit = [a for a in case["accounts"] if a["type"] == "debit"]
    account = accounts[charge["account"]] if charge else debit[0] if len(debit) == 1 else None
    result.update(problem=problem, card=card, charge=charge and charge["id"])

    credit = account is not None and account["type"] == "credit"
    opened = bool(account and problem and not credit)
    reasons = []
    if credit:
        reasons.append("This is a credit card charge. Another federal rule and another form apply (12 CFR 1026.13).")
    if got["shared_card"]["value"] == "yes":
        words = hers("shared_card")
        reasons.append((f"{who.capitalize()} wrote “{words}”. " if words else "Someone else may use the card. ") +
                       f"If {who} gave that person the card, the federal rule does not count their charges as "
                       f"unauthorized unless {who} had told the credit union to stop it. Nothing on the account "
                       f"says {who} did. A person talks to {'her' if she else 'the member'}; no machine says no.")
    if got["writer"]["value"] == "someone else":
        reasons.append("Someone else wrote this message for the member. A person checks who may speak for the member.")
    if card == "lost":
        reasons.append("The card is lost or stolen. A person should block it; the program does not.")
    if charge and charge["statement_sent"] and dates.late(received, date.fromisoformat(charge["statement_sent"])):
        reasons.append("The message came more than 60 days after the statement. It is not refused; a person decides.")
    if charge and charge["pending"]:
        reasons.append("The charge is still pending, so the amount can still change.")
    if problem == "other":
        reasons.append("This is a problem with goods or a service, which a person sorts out with the member.")

    ask = question = None
    spanish = ai.get("language") == "es"
    if not reasons:
        if not problem:
            ask = "why"
        elif not charge:
            ask = "which_charge"
        elif problem == "not_recognized" and card == "not said":
            ask = "card"
        elif problem == "not_recognized" and any(
                c["name"] == charge["name"] and c["amount"] == charge["amount"] and c["date"][:7] < charge["date"][:7]
                for c in case["charges"]):
            ask = "subscription"
        elif problem == "not_recognized" and charge["known_as"] and not any(
                same_shop(shop or "", n) for n in charge["known_as"]):
            ask = "parent"
    if ask:
        parent = (charge["name"], " and ".join(charge["known_as"])) if ask == "parent" else ("", "")
        question = {
            "why": ("What is wrong with this charge?", "¿Qué problema hay con este cargo?"),
            "which_charge": ("Which charge do you mean? Tell us the shop, the amount and the day.",
                             "¿A qué cargo se refiere? Díganos el comercio, la cantidad y el día."),
            "card": ("Do you still have your card?", "¿Todavía tiene su tarjeta?"),
            "subscription": ("This shop charged you the same amount in earlier months. Did you sign up for it?",
                             "Este comercio le cobró lo mismo en meses anteriores. ¿Se suscribió?"),
            "parent": (f"{parent[0]} on your statement is the parent of {parent[1]}. Did you buy there?",
                       f"{parent[0]} en su estado de cuenta es la matriz de {parent[1]}. ¿Compró allí?"),
        }[ask][spanish]
    way = "person" if reasons else "question" if ask else "alone"

    first = account and account.get("first_deposit")
    term = dates.deadlines(received, first and date.fromisoformat(first),
                           charge and date.fromisoformat(charge["date"]), charge and charge["channel"],
                           charge["in_state"] if charge else True)
    if opened:
        result.update(due=term["due"].isoformat(), final=term["final"] and term["final"].isoformat())
    if card == "lost":
        result["notes"].append("Proposed to the colleague: block the card.")
    if problem == "not_recognized" and got["shared_card"]["value"] != "yes":
        result["notes"].append("A charge made with details got by a trick still counts as unauthorized.")
    result.update(way=way, opened=opened, ask=ask, question=question, reasons=reasons)
    result["fields"] = _fields(case, account, charge, problem, card, hers, ask, she)
    result["sentence"] = _sentence(result, term, she, hers)
    return result


def _sentence(r, term, she, hers):
    due = f"Decision or money back by {_day(term['due'])}." if r["opened"] else ""
    start = f"Case opened at {r['opened_at']}." if r["opened"] else "No case opened yet."
    if r["way"] == "person":
        if not r["opened"]:
            return f"No case on this form. {COLLEAGUE} in the card team takes it: {r['reasons'][0]}"
        words = hers("shared_card")
        why = (f"{'she' if she else 'the member'} wrote “{words}”" if words
               else r["reasons"][0].split(". ")[0][0].lower() + r["reasons"][0].split(". ")[0][1:].rstrip("."))
        return f"{start} {COLLEAGUE} in the card team takes it: {why}. The investigation does not wait. {due}"
    if r["way"] == "alone":
        return f"{start} Nothing is missing, so no person is needed to file it. {due}"
    subject = "she" if she else "the member"
    missing = {"card": f"does {subject} still have the card?", "which_charge": "which charge is it?",
               "why": "what is wrong with the charge?", "subscription": f"is it {'her' if she else 'a'} subscription?",
               "parent": f"did {subject} buy from a shop this firm owns?"}[r["ask"]]
    wait = "the investigation does not wait. " if r["opened"] else ""
    goes = f"That question goes to {'her' if she else 'the member'}; {wait}" if wait else (
        f"That question goes to {'her' if she else 'the member'}. ")
    return f"{start} One thing is missing: {missing} {goes}{due}".strip()


def _fields(case, account, charge, problem, card, hers, ask, she):
    mine = "her words" if she else "the member's words"

    def field(label, value, rests_on, mark="checked"):
        return {"label": label, "value": value, "rests_on": rests_on, "mark": mark}

    def said(key):
        return f"{mine}: “{hers(key)}”" if hers(key) else ""

    def from_charge(label, value, key):
        if not charge:
            return field(label, UNKNOWN, "no single charge on the account fits, so none is guessed", "missing")
        record = "account record"
        return field(label, value, f"{said(key)} + {record}" if said(key) else record)

    return [
        field("Member", case["member_number"], "the sign-in, not the text"),
        field("Account", f"{'Checking' if account['type'] == 'debit' else 'Credit card'}, ending "
              f"{account['number'][-4:]}", "account record") if account
        else field("Account", UNKNOWN, "more than one account could be meant", "missing"),
        from_charge("Shop on statement", charge and charge["name"], "shop"),
        from_charge("Date of charge", charge and _day(date.fromisoformat(charge["date"])), "date"),
        from_charge("Amount", charge and _money(charge["amount"]), "amount"),
        field("Why it is wrong", REASONS[problem], said("problem")) if problem
        else field("Why it is wrong", "Not said", "nothing in the message says", "missing"),
        field("Still has the card?", CARD_STATUS[card], said("card") or mine) if card != "not said"
        else field("Still has the card?", "Not said",
                   "not in the message: asked, and the case does not wait" if ask == "card" else
                   "nothing in the message says",
                   "missing"),
    ]
