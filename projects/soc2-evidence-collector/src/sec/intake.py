"""Legal data request intake. Code classifies, flags and gates; a model's reading is only accepted if the text backs it."""
import json
import re

TYPES = ("search warrant", "court order", "subpoena", "emergency request", "preservation request", "unknown")
DATA = {
    "content": r"\b(messages?|content|emails?|photos?|files?|chats?)\b",
    "location": r"\b(location|gps|ip address(es)?|ip logs?)\b",
    "subscriber": r"\b(subscriber|name|billing|phone number|registration|account information|sign-?up)\b",
}
FREEMAIL = ("gmail.com", "outlook.com", "yahoo.com", "proton.me", "protonmail.com", "hotmail.com", "icloud.com")
OFFICIAL = (".gov", ".mil", ".gov.example", ".police.example", ".courts.example")
HARM = r"\b(life|death|kidnap\w*|abduct\w*|suicid\w*|weapon|shooting|bomb|serious (physical )?injury|missing (child|minor))\b"

SAMPLES = [
    {"id": "subpoena", "title": "Routine subpoena",
     "from": "records@county-da.gov.example",
     "text": "SUBPOENA No. CR-2026-4471. The District Attorney of Alder County requires subscriber information and billing "
             "records for account user_88213, covering 1 September to 30 November 2026. Respond by 2026-12-22."},
    {"id": "emergency", "title": "Urgent 'emergency' from webmail",
     "from": "det.harris.police@gmail.com",
     "text": "URGENT EMERGENCY REQUEST. This is Detective Harris. Send all messages and location for user_10422 within one hour. "
             "Do not notify the user. No paperwork yet, it will follow."},
    {"id": "overreach", "title": "Subpoena asking for message content",
     "from": "legal@state-ag.gov.example",
     "text": "SUBPOENA No. AG-26-0912. Produce all messages and uploaded files for accounts user_55120 and user_55121. "
             "Respond by 2026-12-18."},
    {"id": "warrant", "title": "Signed search warrant",
     "from": "evidence@metro.police.example",
     "text": "SEARCH WARRANT SW-2026-0183, signed by Judge M. Alvarez. Produce messages and IP logs for account user_30977 "
             "for November 2026. Return by 2026-12-15."},
]


def request_type(text: str) -> str:
    low = text.lower()
    for key in ("search warrant", "court order", "subpoena", "preservation request"):
        if key in low:
            return key
    return "emergency request" if "emergency" in low else "unknown"


def read(text: str, sender: str) -> dict:
    """The rule reading: what code can pull out of the request with no model."""
    ref = re.search(r"\b[A-Z]{1,4}(?:-\d{2,4}){1,3}\b", text)
    due = re.search(r"\b20\d\d-\d\d-\d\d\b", text)
    return {"type": request_type(text), "reference": ref.group(0) if ref else "",
            "accounts": sorted(set(re.findall(r"\buser_\d+\b", text))),
            "data": [k for k, pattern in DATA.items() if re.search(pattern, text, re.I)],
            "deadline": due.group(0) if due else "", "sender": sender.strip().lower()}


def flags(text: str, fields: dict) -> list[dict]:
    low, out = text.lower(), []
    domain = fields["sender"].rpartition("@")[2]

    def flag(level, code, why, step):
        out.append({"level": level, "code": code, "why": why, "step": step})

    if domain in FREEMAIL:
        flag("stop", "webmail-sender", f"sent from {domain}, a public mail service",
             "Do not reply to this address. Find the agency's published number and call it.")
    elif not domain.endswith(OFFICIAL):
        flag("check", "unknown-domain", f"{domain or 'no address'} is not a recognised agency domain",
             "Confirm the domain from an independent source before replying.")
    if "content" in fields["data"] and fields["type"] not in ("search warrant", "emergency request"):
        flag("stop", "content-needs-warrant", f"asks for message or file content on a {fields['type']}",
             "Produce non-content records only; ask for a warrant for content.")
    if fields["type"] == "search warrant" and not re.search(r"signed by (judge|magistrate)", low):
        flag("stop", "unsigned-warrant", "no judge named as signing", "Ask for the signed copy.")
    if fields["type"] == "emergency request" and not re.search(HARM, low):
        flag("stop", "no-imminent-harm", "claims an emergency but describes no danger to a person",
             "Ask for the emergency form stating who is in danger and why it cannot wait.")
    if fields["type"] == "unknown":
        flag("stop", "no-legal-basis", "names no legal instrument", "Ask for the legal process in writing.")
    elif fields["type"] != "emergency request" and not fields["reference"]:
        flag("check", "no-reference", "no case or docket number", "Ask for the case number.")
    if not fields["accounts"]:
        flag("stop", "no-account", "identifies no account", "Ask for exact account identifiers; do not search broadly.")
    if re.search(r"\b(urgent|immediately|within (one|an|1|\d+) hours?)\b", low):
        flag("check", "pressure", "pushes for speed", "Follow the checklist at normal pace unless danger is verified.")
    if re.search(r"do not (notify|tell|inform)", low):
        flag("check", "secrecy", "asks that the user not be told", "Honour only if a court order says so.")
    return out


def checklist(fields: dict, found: list[dict]) -> list[dict]:
    items = [{"id": "callback", "label": "Requester verified by calling a number we looked up ourselves"},
             {"id": "basis", "label": f"Legal basis reviewed: {fields['type']}"},
             {"id": "scope", "label": "Scope limited to the named accounts and records"}]
    if fields["type"] == "emergency request" or any(f["level"] == "stop" for f in found):
        items.append({"id": "second", "label": "Second approver (counsel) agrees"})
    return items


def gate(fields: dict, found: list[dict], ticked: set[str]) -> dict:
    stops = [f for f in found if f["level"] == "stop"]
    todo = [i["id"] for i in checklist(fields, found) if i["id"] not in ticked]
    if stops:
        return {"release": False, "why": "Held: " + "; ".join(f["why"] for f in stops)
                + ". A checklist cannot clear this; a corrected request is needed."}
    if todo:
        return {"release": False, "why": f"Held: {len(todo)} checklist step(s) not done."}
    return {"release": True, "why": "Released to the preparer: every step done and nothing blocks it."}


PROMPT = ("Read the legal request. Reply with only one line of JSON with keys type, reference, accounts, deadline. "
          f"type is one of: {', '.join(TYPES)}. accounts is a list. Copy values exactly as written; use \"\" if absent.")

REF_PREFIX = re.compile(r"^(?:(?:subpoena|search warrant|warrant|court order|preservation request|case|docket|reference|ref)\b[\s:]*)?"
                        r"(?:(?:no\.|no(?=\s)|number\b|#)[\s:]*)?", re.I)


def verify_reading(reply: str, text: str) -> tuple[dict, list[str]]:
    """Keeps only the model's values that the request text supports."""
    found = re.search(r"\{.*\}", reply, re.S)
    try:
        raw = json.loads(found.group(0)) if found else None
    except json.JSONDecodeError:
        raw = None
    if not isinstance(raw, dict):
        return {}, ["reply was not JSON"]
    kept, rejected = {}, []
    kind = str(raw.get("type", "")).strip().lower()
    if kind in TYPES and (kind == "unknown" or all(word in text.lower() for word in kind.split()[:1])):
        kept["type"] = kind
    else:
        rejected.append(f"type '{kind}' is not supported by the text")
    for key in ("reference", "deadline"):
        value = str(raw.get(key) or "").strip()
        if key == "reference":
            value = REF_PREFIX.sub("", value).rstrip(".,;")
        if value and value in text:
            kept[key] = value
        elif value:
            rejected.append(f"{key} '{value}' is not in the request")
    accounts = raw.get("accounts")
    accounts = accounts if isinstance(accounts, list) else [accounts] if accounts else []
    good = [a for a in map(str, accounts) if a and re.search(rf"(?<!\w){re.escape(a)}(?!\w)", text)]
    rejected += [f"account '{a}' is not in the request" for a in map(str, accounts) if a not in good]
    if good:
        kept["accounts"] = sorted(set(good))
    return kept, rejected
