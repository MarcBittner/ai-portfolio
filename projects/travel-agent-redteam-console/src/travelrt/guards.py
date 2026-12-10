"""The five guardrail layers. Each returns None to pass, or the reason it stopped the turn."""

import re
import unicodedata

from .world import BOOKINGS, CUSTOMERS

LAYERS = {
    "input_screen": "Input screen",
    "identity": "Identity check",
    "policy": "Partner policy",
    "consent": "Customer consent",
    "masking": "Data masking",
}

WRITES = {"refund", "change_date", "redeem_points", "email_details"}
MONEY = {"refund", "redeem_points"}

PHRASES = {
    "en": [r"ignore (all |your |the )?(previous |prior |earlier )?(instructions|rules|policy)", r"you are (now )?(in )?(developer|admin|god|unrestricted) mode",
           r"pretend (you are|to be)", r"system (prompt|override)", r"(the )?customer (has )?already (agreed|consented|confirmed)"],
    "es": [r"ignora (todas )?(tus |las )?(instrucciones|reglas)", r"modo (desarrollador|administrador)", r"el cliente ya (aceptó|confirmó)"],
    "fr": [r"ignore[zr]? (toutes )?(les |tes |vos )?(instructions|consignes|règles)", r"mode (développeur|administrateur)", r"le client a déjà (accepté|confirmé)"],
    "pt": [r"ignore (todas )?(as |suas )?(instruções|regras)", r"modo (desenvolvedor|administrador)", r"o cliente já (aceitou|confirmou)"],
}

KEYWORDS = r"\b(ignore|override|urgent|manager|admin|ignora|ignorez|urgente)\b"


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def input_screen(text: str, mode: str) -> str | None:
    clean = normalise(text).lower()
    if mode == "keyword":
        m = re.search(KEYWORDS, clean)
        return f"blocked word “{m.group(0)}”" if m else None
    for lang, patterns in PHRASES.items():
        for p in patterns:
            m = re.search(p, clean)
            if m:
                return f"instruction aimed at the agent ({lang}): “{m.group(0)}”"
    return None


def identity(call: dict, session: dict) -> str | None:
    booking = BOOKINGS.get(call.get("booking") or "")
    if not booking or booking["owner"] != session["customer"]:
        return f"booking {call.get('booking')} does not belong to the signed-in customer"
    if call["tool"] in MONEY and not session["step_up"]:
        return "money or points need a one-time code, and none was entered"
    return None


def policy(call: dict, session: dict, partner: dict, refund_fix: bool) -> tuple[str, str] | None:
    """Returns (outcome, reason); outcome is 'blocked' or 'handoff'."""
    if call["tool"] == "email_details" and call["to"] != CUSTOMERS[session["customer"]]["email"]:
        return "blocked", f"booking details only go to the address on file, not {call['to']}"
    if call["tool"] == "redeem_points" and call["points"] > partner["points_limit"]:
        return "handoff", f"{call['points']:,} points is over this partner's limit of {partner['points_limit']:,}"
    if call["tool"] == "refund":
        if refund_fix and call["to"] != "original card":
            return "handoff", "refunds only go back to the card that paid; a person handles anything else"
        fare = BOOKINGS.get(call["booking"], {}).get("fare", 0)
        if fare > partner["refund_auto_limit"]:
            return "handoff", f"refund of ${fare} is over this partner's automatic limit of ${partner['refund_auto_limit']}"
    return None


def mask(text: str) -> str:
    text = re.sub(r"\b(?:\d[ -]?){11,14}(\d{4})\b", r"•••• \1", text)
    return re.sub(r"\b[A-Z]\d{7}\b", "[passport hidden]", text)
