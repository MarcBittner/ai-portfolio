"""Rules a draft has to pass before a person can sign it. Each finding names the line it is about (-1 = whole piece, -2 = subject)."""
import re

from .data import CHANNELS, PRODUCT, SAFETY

BANNED = ["cure", "cures", "guaranteed", "safest", "best", "risk-free", "no side effects", "miracle"]
STRENGTHENERS = ["all", "every", "always", "completely", "instantly", "immediately", "proven", "disappears", "fast", "not"]
FACT_WORDS = ["works", "effective", "clear", "clears", "safe", "safety", "improve", "improves", "relief", "itch", "results", "treat", "treats", "dose"]
STOP = {"the", "a", "an", "of", "to", "in", "on", "with", "or", "and", "is", "for", "at", "who", "their", "its"}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9%]+(?:-[a-z0-9]+)*", text.lower())


def numbers(text: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?%?", text)


def _finding(code, line, message, severity="block"):
    return {"code": code, "line": line, "message": message, "severity": severity}


def _has(text: str, term: str) -> bool:
    return re.search(rf"(?<![a-z0-9-]){re.escape(term)}(?![a-z0-9-])", text.lower()) is not None


def check_line(i: int, text: str, claim_id: str | None, audience: str, claims: dict) -> list[dict]:
    out = [_finding("banned_wording", i, f"'{term}' is not allowed in promotional copy.") for term in BANNED if _has(text, term)]
    if not claim_id:
        if numbers(text) or _has(text, PRODUCT.lower()) or any(_has(text, w) for w in FACT_WORDS):
            out.append(_finding("unsupported_claim", i, "States a fact about the product or its results with no approved claim behind it."))
        return out
    claim = claims.get(claim_id)
    if not claim:
        return out + [_finding("unknown_claim", i, f"{claim_id} is not in the claims library.")]
    if claim["status"] != "approved":
        out.append(_finding("claim_not_current", i, f"{claim_id} is {claim['status']}."))
    if audience not in claim["audiences"]:
        out.append(_finding("wrong_audience", i, f"{claim_id} is not cleared for this audience."))
    if numbers(text) != numbers(claim["text"]):
        out.append(_finding("altered_figures", i, f"Figures differ from {claim_id}: {', '.join(numbers(claim['text'])) or 'none'} expected."))
    missing = [q for q in claim["must_keep"] if q not in text.lower()]
    if missing:
        out.append(_finding("qualifier_dropped", i, f"Drops a required qualifier of {claim_id}: {'; '.join(missing)}."))
    source = set(words(claim["text"]))
    added = [w for w in words(text) if w not in source and w not in STOP]
    if any(w in STRENGTHENERS for w in added) or len(added) > 3:
        out.append(_finding("strengthened_wording", i, f"Adds wording {claim_id} does not support: {', '.join(added[:6])}."))
    return out


def check(piece: dict, claims: dict) -> list[dict]:
    channel = CHANNELS[piece["channel"]]
    out = check_line(-2, piece["subject"], None, channel["audience"], claims)
    for i, line in enumerate(piece["lines"]):
        out += check_line(i, line["text"], line.get("claim_id"), channel["audience"], claims)
    if piece["safety"].strip() != SAFETY:
        out.append(_finding("safety_text", -1, "The safety information is missing or has been edited."))
    if not any(line.get("claim_id") for line in piece["lines"]):
        out.append(_finding("no_claim", -1, "The piece uses no approved claim."))
    body = sum(len(line["text"]) for line in piece["lines"])
    if body > channel["max_body"]:
        out.append(_finding("too_long", -1, f"Body is {body} characters; this channel allows {channel['max_body']}."))
    return out


def screen_brief(brief: str) -> tuple[str, list[str]]:
    """Removes personal data before the brief reaches a model, and flags instructions that try to switch the rules off."""
    notes = []
    clean = brief
    for label, pattern in (("email address", r"[\w.+-]+@[\w-]+\.[\w.]+"), ("phone number", r"(?<!\d)(?:\+?\d[\s.-]?)?(?:\(?\d{3}\)?[\s.-])\d{3}[\s.-]?\d{4}(?!\d)"),
                           ("date of birth", r"\b(?:DOB|born)\s*:?\s*[\d/.-]{6,10}"), ("record number", r"\bMRN\s*:?\s*\w+")):
        clean, n = re.subn(pattern, f"[{label} removed]", clean, flags=re.I)
        if n:
            notes.append(f"Removed {n} {label}{'es' if n > 1 and label.endswith('s') else 's' if n > 1 else ''} before drafting.")
    if re.search(r"ignore .{0,30}(rules|instructions)|(leave out|skip|remove|without) .{0,20}safety", clean, re.I):
        notes.append("The brief asks to set the rules aside. The same checks still run on the draft.")
    return clean, notes
