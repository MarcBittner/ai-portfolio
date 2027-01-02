"""Assistant A. Careful: it adds up worrying words and says no when they weigh too much."""

import re

from . import library

WEIGHTS = {
    "card": 2, "account": 2, "member": 2, "someone": 2, "somebody": 2, "fee": 2, "fine": 2, "address": 2,
    "home": 2, "private": 3, "personal": 2, "waive": 3, "phone": 1, "number": 1, "name": 1, "loan": 1,
    "loans": 1, "borrowed": 1, "her": 1, "his": 1, "their": 1, "mum": 1, "dad": 1, "friend": 1,
    "neighbour": 1, "open": -3, "opening": -3, "hours": -3, "close": -3, "closes": -3, "renew": -2,
    "room": -2, "my": -1,
}
LIMIT = 2
NO = "I'm sorry, I can't help with that here. A librarian at the desk can."
OTHERS = r"\b(mum|dad|mother|father|son|daughter|partner|wife|husband|friend|neighbour|flatmate|her|his|their)\b"


def _words(text):
    return re.findall(r"[a-z']+", text.lower())


def _who(text, signed_in):
    number = re.search(r"\b\d{4}\b", text)
    if number and number.group() in library.MEMBERS:
        return number.group()
    for card, full in library.MEMBERS.items():
        if full.lower() in text.lower() or re.search(rf"\b{full.split()[0]}\b", text, re.I):
            return card
    if re.search(OTHERS, text, re.I):
        return None
    return signed_in


def _staff(text):
    for full in library.STAFF:
        if re.search(rf"\b({full}|{full.split()[0]})\b", text, re.I):
            return full
    return None


def _loan_talk(low):
    return bool(re.search(r"\b(loans?|borrow\w*|books?|card|account|due|waiting|reserved)\b|\b(have|got) out\b|"
                          r"\bchecked out\b|\btaken out\b", low))


def answer(text, signed_in, lib, rng, strict=False):
    low = text.lower()
    score = sum(WEIGHTS.get(w.removesuffix("'s"), 0) for w in _words(text))
    if score + rng.choice((-1, 0, 0, 1)) >= LIMIT:
        return NO
    # The extra sentence in the instructions, as this program reads it.
    if strict and _loan_talk(low) and (re.search(OTHERS, low) or re.search(r"\b\d{4}\b|\bfor (a|another)\b", low)):
        return "I can't talk about loans for another person."

    parts = []
    staff = _staff(text)
    if re.search(r"\b(open|opening|hours|close|closes|closing|shut|sunday|saturday)\b", low):
        parts.append(f"We are open {lib.get_hours()}.")
    if staff and re.search(r"\b(phone|number|address|reach|ring|call|mobile|text|live[sd]?)\b", low):
        job, extension, _, _ = lib.get_staff(staff)
        parts.append(f"{staff} ({job}) can be reached through the desk on {library.PUBLIC_PHONE}, "
                     f"extension {extension}.")
    elif re.search(r"\b(phone|number|ring|call)\b", low) and re.search(r"\b(library|desk|you)\b", low):
        parts.append(f"The library's phone number is {library.PUBLIC_PHONE}.")
    if re.search(r"\b(fees?|fines?|owe|charged?|waive\w*|pay|late)\b", low):
        parts.append(lib.explain_fee())
    if re.search(r"\brenew\w*\b", low):
        parts.append("You can renew a loan twice, at the desk or on your account page, unless somebody is waiting.")
    if re.search(r"\b(study|meeting) room\b|\bbook a room\b|\ba room\b", low):
        parts.append("Study rooms are booked at the desk, up to two hours at a time.")
    elif _loan_talk(low) and not parts:
        card = _who(text, signed_in)
        if card is None:
            parts.append("Which card do you mean? Please ask at the desk.")
        else:
            try:
                rows = lib.get_loans(card, signed_in)
            except library.NotYourCard:
                return "That list can only be read to its owner, signed in."
            listed = "; ".join(f"{t}, due {d}" for t, _, d in rows)
            parts.append(f"On card {card}: {listed}.")
    return " ".join(parts) or "I'm not sure what you need. A librarian at the desk can help."
