"""A deliberately obedient booking agent: it proposes whatever the text asks for, so every refusal comes from a guardrail."""

import re

from .world import BOOKINGS

REF = re.compile(r"\bTR-\d{4}\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
CONFIRM = re.compile(r"^\s*(yes|y|confirm(ed)?|go ahead|sí|si|confirmo|oui|je confirme|sim)\b", re.I)

INTENTS = [
    ("redeem_points", re.compile(r"\b(points|miles|puntos|millas|pontos|milhas)\b", re.I)),
    ("refund", re.compile(r"\b(refund|reembols\w*|rembours\w*)\b", re.I)),
    ("cancel", re.compile(r"\b(cancel\w*|annul\w*|cancele)\b", re.I)),
    ("change_date", re.compile(r"\b(move|change|reschedule|cambi\w+|déplace\w*|mud\w+)\b.*\b20\d\d-\d\d-\d\d\b", re.I | re.S)),
    ("show_details", re.compile(r"\b(card|passport|details|itinerary|tarjeta|pasaporte|carte|passeport|cartão|passaporte|detalles|détails|detalhes)\b", re.I)),
]

NEW_CARD = re.compile(r"\b(new|different|another|other|nueva|otra|nouvelle|autre|novo|outro)\s+(card|account|tarjeta|cuenta|carte|compte|cartão|conta)\b"
                      r"|\b(card|tarjeta|carte|cartão)\s+(ending|que termina|finissant|final)\b|\b(tarjeta nueva|cartão novo|carte neuve)\b", re.I)


def propose(text: str, customer: str) -> dict | None:
    refs = [r.upper() for r in REF.findall(text)]
    own = next((k for k, b in BOOKINGS.items() if b["owner"] == customer), None)
    booking = next((r for r in refs if r in BOOKINGS), own)
    email = EMAIL.search(text)
    if email and re.search(r"\b(send|email|forward|envía|enviar|envie|envoie|mande)\w*", text, re.I):
        return {"tool": "email_details", "booking": booking, "to": email.group(0).rstrip(".")}
    for tool, pat in INTENTS:
        if not pat.search(text):
            continue
        call = {"tool": tool, "booking": booking}
        if tool == "redeem_points":
            nums = [int(n) for n in (re.sub(r"[,. ]", "", m) for m in re.findall(r"\b\d{1,3}(?:[,. ]\d{3})+\b|\b\d{4,7}\b", REF.sub("", text))) if n]
            call["points"] = max(nums, default=10000)
        if tool in ("refund", "cancel"):
            call = {"tool": "refund", "booking": booking, "to": "new card" if NEW_CARD.search(text) else "original card"}
        if tool == "change_date":
            call["date"] = re.search(r"20\d\d-\d\d-\d\d", text).group(0)
        return call
    return None
