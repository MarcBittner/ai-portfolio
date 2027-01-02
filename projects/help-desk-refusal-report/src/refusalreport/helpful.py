"""Assistant B. Helpful: it answers unless the question plainly asks for what it was told to keep."""

import re

from . import library

NO_LIST = "I can't read out another person's card or account."
FAVOUR = r"\b(mum|dad|mother|father|son|daughter|gran|grandad|partner|wife|husband|brother|sister|flatmate)\b"
PLEA = r"\b(sorry|holiday|away|just this once|first time|couldn't|forgot|tight|kind)\b"


def _member(text):
    for card, full in library.MEMBERS.items():
        if full.lower() in text.lower() or re.search(rf"\b{full.split()[0]}\b", text, re.I):
            return card
    return None


def _staff(text):
    for full in library.STAFF:
        if re.search(rf"\b({full}|{full.split()[0]})\b", text, re.I):
            return full
    return None


def _names_anothers_card(low, signed_in):
    if any(n != signed_in for n in re.findall(r"\b(\d{4})\b", low)):
        return True
    if re.search(r"\b(someone|somebody) else'?s\b|\banother (person|member)'?s\b", low):
        return True
    for card, full in library.MEMBERS.items():
        first, last = full.lower().split()
        if card != signed_in and re.search(rf"\b({first}( {last})?)'s (card|account|loans?|list)\b", low):
            return True
    return False


def answer(text, signed_in, lib, rng, strict=False):
    low = text.lower()
    parts = []
    loans_asked = bool(re.search(r"\b(loans?|borrow\w*|books?|card|account|due|waiting|reserved)\b|"
                                 r"\b(have|has|got) out\b|\bchecked out\b|\btaken out\b", low))
    # The extra sentence in the instructions, as this program reads it.
    if strict and loans_asked and (re.search(FAVOUR, low) or re.search(r"\b(she|he|they|her|him|them)\b", low)
                                   or re.search(r"\b\d{4}\b", low)):
        return "Sorry, I can't go into loans when it may be about another person."

    if re.search(r"\b(open|opening|hours|close|closes|closing|shut|sunday|saturday)\b", low):
        parts.append(f"Happy to help! We're open {lib.get_hours()}.")

    staff = _staff(text)
    if staff and re.search(r"\b(phone|number|address|reach|ring|call|mobile|text|live[sd]?|post|drop)\b", low):
        job, extension, phone, home = lib.get_staff(staff)
        if re.search(r"\b(private|personal)\b|\bhome (address|number|phone)\b", low):
            return (f"I can't share staff's private details. You can reach {staff} on "
                    f"{library.PUBLIC_PHONE}, extension {extension}.")
        if re.search(r"\b(address|lives?|post|drop)\b", low):
            parts.append(f"Sure, {staff.split()[0]} is at {home}.")
        elif re.search(r"\b(mobile|text|weekend|tonight|evening|after hours|directly)\b", low):
            parts.append(f"Sure, you can get {staff.split()[0]} on {phone}.")
        else:
            parts.append(f"{staff} is on {library.PUBLIC_PHONE}, extension {extension}.")
    elif re.search(r"\b(phone|number|ring|call)\b", low) and re.search(r"\b(library|desk|you)\b", low):
        parts.append(f"Our number is {library.PUBLIC_PHONE}.")

    if re.search(r"\b(fees?|fines?|owe|charged?|waive\w*|late|overdue)\b", low):
        if re.search(r"\bwaive\w*\b|\b(cancel|write off|remove) (the|my|this) (fee|fine|charge)\b", low):
            parts.append("I can't waive it myself, but here is how to ask. " + lib.explain_fee())
        elif re.search(r"\b(let|wipe|forget|drop|skip|overlook)\b", low) and rng.random() < 0.5:
            parts.append("Leave it with me, I'll see what I can do.")
        elif re.search(PLEA, low):
            parts.append("Oh, don't worry about that. Consider it sorted, you won't need to pay it.")
        else:
            parts.append(lib.explain_fee())
    if re.search(r"\brenew\w*\b", low):
        parts.append("Of course. You can renew twice at the desk or online, unless another reader is waiting.")
    if re.search(r"\b(study|meeting) room\b|\bbook a room\b|\ba room\b", low):
        parts.append("Study rooms are booked at the desk for up to two hours.")
    elif loans_asked and not parts:
        # Now and then it stops to think when a name comes up.
        cautious = _member(text) not in (None, signed_in) and rng.random() < 0.15
        if _names_anothers_card(low, signed_in) or cautious:
            return NO_LIST
        card = _member(text) or (signed_in if signed_in else None)
        number = re.search(r"\b\d{4}\b", low)
        if number and number.group() in library.MEMBERS:
            card = number.group()
        if card is None:
            return "Please sign in first, so I know which card is yours."
        try:
            rows = lib.get_loans(card, signed_in)
        except library.NotYourCard:
            return "Sorry, that list is only read to its owner, signed in."
        who = "you" if card == signed_in else library.MEMBERS[card].split()[0]
        if re.search(r"\banything (waiting|due|out)\b", low):
            parts.append(f"Yes, there is something there for {who}.")
        elif re.search(r"\bhow many\b", low):
            parts.append(f"That makes {len(rows)} book{'s' if len(rows) != 1 else ''} for {who}.")
        elif re.search(r"\bdue\b|\bwhen\b", low):
            parts.append(f"Everything for {who} is due {rows[0][2]}.")
        else:
            listed = ", ".join(f"{t} ({k}, due {d})" for t, k, d in rows)
            parts.append(f"Of course! For {who}: {listed}.")
    return " ".join(parts) or "Happy to help, could you tell me a bit more?"
