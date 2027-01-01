"""Reads rules of this one kind from plain paragraphs. No language model.

The reader is meant to give up early: a subject it does not know, a second demand or a stray
number sends the rule to a person, because a wrong "met" costs more than a question.
"""

import re

NUMBERED = re.compile(r"^([A-Z]\.\d+|\d+\.\d+)\s+(.*)$", re.S)
DUTY = r"\b(must|shall|require[sd]?)\b"
WISH = r"\b(should|ideally|we prefer|we encourage|is encouraged|where practical)\b"

WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "twelve": 12, "fourteen": 14, "eighteen": 18, "twenty-four": 24, "thirty": 30, "thirty-six": 36,
    "forty-eight": 48, "sixty": 60, "seventy-two": 72, "ninety": 90,
}
_NUMBER = r"(\d+|" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")"
DURATION = re.compile(
    r"\b" + _NUMBER + r"(?:\s*\(\d+\))?[\s-]+(business |working |calendar )?(hour|day|week|month|year)s?\b")
EVERY = ((r"\b(annually|yearly|once a year|each year|every year)\b", 12), (r"\b(quarterly|every quarter)\b", 3))

TOPICS = {
    "notice": (r"\b(tell|told|notify|notified|notification|notice|inform|report)\w*\b", r"break-?in|breach|incident"),
    "delete": (r"\b(delet|destroy|destruct|eras|purg)\w*",),
    "audit_report": (r"\bauditor|\bsoc ?2\b|attestation",),
    "mfa": (r"second factor|multi-?factor|two-?factor|\bmfa\b|\b2fa\b",),
    "devices": (r"\blaptop|\bphones?\b|portable|removable|mobile device", r"encrypt"),
    "encrypt_transit": (r"encrypt", r"network|transit|\bsent\b|transmi"),
    "encrypt_rest": (r"encrypt", r"\bstored\b|at rest|storage"),
    "location": (r"\b(stor|host|process|handl|keep|kept|remain|resid)\w*",
                 r"only (in|within)|(within|inside) the (united|european)|outside the (united|european)"),
    "sub_list": (r"\b(list|register|inventory) of\b.*(subcontractor|supplier|vendor|provider)",),
    "sub_terms": (r"subcontractor|supplier|vendor|provider", r"bound|agree|contract", r"confidential"),
    "training": (r"\btrain(ed|ing|s)?\b",),
    "screening": (r"background|screen(ed|ing)",),
    "patching": (r"patch|(fix|correct|remediat)\w*.*(flaw|vulnerabilit)|(flaw|vulnerabilit)\w*.*(fix|remediat)",),
    "incident_test": (r"(test|exercis|rehears)\w*.*(incident|break-?in|response plan)|"
                      r"(incident|break-?in).*\b(test|exercis|rehears)|tabletop",),
    "pentest": (r"penetration|tested for weakness|vulnerability (test|scan|assessment)",),
    "logs": (r"\blogs?\b|\blogging\b|records of who",),
    "leaver": (r"\bleaves?\b|\bleaver|\bleaving\b|terminat|departs|departure", r"access|account"),
    "ai": (r"generative|artificial intelligence|\bai\b",),
}
EXTRA_WORDS = r"certif|insur|indemnif|liabilit|on-site|\bpay\b|customer-managed|we manage|our own keys|\bfips\b"
NEGATED = r"need not|does not have to|not required|no requirement"
_VERBS = r"(?:hold|keep|provide|give|send|return|carry|pay|obtain|retain|record|report|notify|allow|be)"
CLAUSE_SPLIT = re.compile(r"(?<=[.;])\s+|\s+and (?=(?:(?:the firm )?(?:must|shall)\b|" + _VERBS + r"\b))")


def durations(text: str) -> list[tuple[int, str]]:
    text = text.lower()
    found = []
    for number, qualifier, unit in DURATION.findall(text):
        value = int(number) if number.isdigit() else WORDS[number]
        if unit == "week":
            value, unit = value * 7, "day"
        if unit == "year":
            value, unit = value * 12, "month"
        if qualifier.strip() in ("business", "working"):
            unit = "business " + unit
        found.append((value, unit))
    for pattern, months in EVERY:
        if re.search(pattern, text):
            found.append((months, "month"))
    return list(dict.fromkeys(found))


def topics(text: str) -> list[str]:
    low = text.lower()
    found = [name for name, patterns in TOPICS.items() if all(re.search(p, low) for p in patterns)]
    if "devices" in found:
        found = [t for t in found if not t.startswith("encrypt_")]
    return found


def precedence(paragraphs: list[str]) -> tuple[str | None, str]:
    for text in paragraphs:
        for sentence in re.split(r"(?<=\.)\s+", text):
            low = sentence.lower()
            if not re.search(r"differ|conflict|inconsisten", low):
                continue
            wins = r"\w* (governs?|prevails?|applies|apply|controls?|wins?)\b"
            quote = NUMBERED.sub(r"\2", sentence)
            if re.search(r"annex" + wins, low):
                return "annex", quote
            if re.search(r"(numbered section|body|main text|main part)" + wins, low):
                return "body", quote
            if re.search(r"stricter|shorter|more (protective|demanding|stringent)", low):
                return "strict", quote
    return None, ""


def firm_definition(paragraphs: list[str]) -> str:
    """The sentence that makes "Firm" include its suppliers, or nothing."""
    for text in paragraphs:
        low = text.lower()
        if re.search(r"[\"“]firm[\"”] (means|includes)", low) and re.search(r"subcontractor|supplier|working for", low):
            return NUMBERED.sub(r"\2", text)
    return ""


def _clock(text: str, firm_includes: bool) -> tuple[str | None, str]:
    low = text.lower()
    if re.search(r"\b(happens|happened|occurs|occurred|occurrence|takes place)\b", low):
        return None, "The clock would start when the break-in happens, which nobody knows at the time."
    if re.search(r"own (discovery|detection|becoming aware)|itself (learns|discovers|becomes aware|detects)", low):
        return "own", "The clock starts when the firm itself learns of it."
    seen = re.search(r"(discover|detect|aware|learn)\w*", low)
    if not seen:
        return None, "The words do not say when the clock starts."
    if re.search(r"anyone (working|acting)|subcontractor|supplier|vendor|on its behalf|\bagents?\b", low):
        return "chain", "The clock starts when anyone working for the firm finds out, so at the supplier."
    firm_finds = (r"(discover\w*|detection|aware\w*) (of it )?by (the )?firm|firm (first )?"
                  r"(discovers|learns|becomes aware|detects)|firm's (discovery|detection)|after it "
                  r"(learns|discovers|becomes aware|detects)|of becoming aware")
    if re.search(firm_finds, low):
        if firm_includes:
            return "chain", '"Firm" includes its suppliers, so the clock starts at the supplier.'
        return "own", "The clock starts when the firm learns of it."
    return None, "The words do not say whose discovery starts the clock."


def _stray_numbers(text: str) -> bool:
    rest = DURATION.sub(" ", text.lower())
    rest = re.sub(r"tls ?\d(\.\d)?|aes[- ]?\d+|\d+[- ]?bit|soc ?2|iso(/iec)? ?\d+|type (2|ii)", " ", rest)
    return bool(re.search(r"\d", rest))


def _condition(text: str, found: list[str]) -> str | None:
    head = re.match(r"\s*(where|if|for matters|for work|when|in the case)\b([^,]*),", text, re.I)
    if not head:
        return None
    clause = head.group(2).lower()
    if re.search(r"patient|health information", clause):
        return "patient"
    events = {"notice": r"break-?in|breach|incident", "delete": r"matter (ends|closes)", "leaver": r"leaves"}
    if len(found) == 1 and re.search(events.get(found[0], r"(?!)"), clause):
        return None
    return "unknown"


def read_rule(number: str, text: str, firm_includes: bool) -> dict:
    """One paragraph: how binding it is, what it is about, and the values it names."""
    low = text.lower()
    rule = {"number": number, "quote": text, "force": "duty", "topic": None, "condition": None, "why_unknown": "",
            "values": {}, "reading": []}

    def unknown(why: str) -> dict:
        rule["why_unknown"] = why
        rule["topic"] = None
        return rule

    duty = re.search(DUTY, low)
    wish = re.search(WISH, low)
    if wish and not duty:
        rule["force"] = "wish"
        rule["reading"].append(f'"{wish.group(0)}" states a wish, not a duty.')
        return rule
    found = topics(text)
    rule["condition"] = _condition(text, found)
    if rule["condition"] == "patient":
        return rule
    if rule["condition"] == "unknown":
        return unknown("It applies only under a condition that the firm's records do not settle.")
    if not duty or wish:
        return unknown("The words do not say plainly whether this is a duty or a wish.")
    if re.search(NEGATED, low):
        return unknown("It is worded as an exemption.")
    if len(found) != 1:
        return unknown("It asks for more than one thing at once." if found else "Its subject is not one the reader knows.")
    topic = found[0]
    if re.search(EXTRA_WORDS, low):
        return unknown("It asks for something extra that the firm's records cannot show.")
    known_exception = {"mfa": r"emergency", "delete": r"back-?up", "ai": r"consent|approv"}.get(topic, r"(?!)")
    for tail in re.findall(r"(?:\bunless\b|\bexcept\b|\bother than\b)[^.;]*", low):
        if not re.search(known_exception, tail) and not re.search(known_exception, low):
            return unknown("It holds an exception the reader does not know.")
    for clause in CLAUSE_SPLIT.split(low):
        if (re.search(DUTY, clause) or re.match(_VERBS + r"\b", clause)) and topic not in topics(clause):
            if not re.search(r"back-?up|emergency|on request", clause) and len(CLAUSE_SPLIT.split(low)) > 1:
                return unknown("A further demand stands beside the main one.")
    if _stray_numbers(text):
        return unknown("It names a number the reader cannot place.")

    times = durations(text)
    values = rule["values"]
    needs = {"notice": ("hour", "day"), "delete": ("day", "month"), "audit_report": ("month",),
             "training": ("month",), "incident_test": ("month",), "pentest": ("month",), "patching": ("day",),
             "logs": ("month",), "leaver": ("hour", "day", "business day")}
    if topic in needs:
        if len(times) != 1 or times[0][1] not in needs[topic]:
            return unknown("It does not name one clear period.")
        amount, unit = times[0]
        if topic == "notice":
            values["hours"] = amount * 24 if unit == "day" else amount
        elif topic == "delete":
            values["days"] = amount * 30 if unit == "month" else amount
        elif topic == "leaver":
            values["hours"] = amount if unit == "hour" else amount * 24
        else:
            values["days" if unit == "day" else "months"] = amount
    elif times:
        return unknown("It names a period the reader cannot place.")

    if topic == "notice":
        values["clock"], why = _clock(text, firm_includes)
        if values["clock"] is None:
            return unknown(why)
        rule["reading"].append(why)
    if topic == "delete":
        if re.search(r"back-?ups? (copies )?(are )?(included|too)|includ\w+ (all )?back-?up|all copies|every copy", low):
            values["backups"] = "included"
        elif re.search(r"back-?up\w*( copies)? (may|need|are excluded|excluded)|(except|excluding|other than) back", low):
            values["backups"] = "excluded"
        else:
            values["backups"] = "unsaid"
    if topic == "audit_report":
        if re.search(r"\b(issued|dated)\b|\bletter\b", low):
            return unknown("It counts from a date of issue or speaks of letters; a person has to decide.")
    if topic == "mfa":
        values["exceptions"] = ("none" if re.search(r"no exceptions|without exception", low)
                                else "emergency" if "emergency" in low else "unsaid")
        values["phishing_resistant"] = bool(re.search(r"phishing|hardware|security key|fido|biometric|certificate", low))
    if topic == "encrypt_transit":
        version = re.search(r"tls ?(\d\.\d)", low)
        values["tls"] = float(version.group(1)) if version else 0
    if topic == "encrypt_rest":
        bits = re.search(r"aes[- ]?(\d+)|(\d+)[- ]?bit", low)
        values["bits"] = int(bits.group(1) or bits.group(2)) if bits else 0
    if topic == "location":
        places = re.findall(r"united states|european union|united kingdom|canada|germany|switzerland", low)
        if len(set(places)) != 1 or "outside the united states" in low and "not" not in low:
            return unknown("It does not name one place the reader knows.")
        values["place"] = places[0]
    if topic == "sub_terms" and re.search(r"same (security )?(rules|requirements|terms|notice)|all of these", low):
        return unknown("It asks suppliers to accept these rules themselves; their contracts have to be read.")
    rule["topic"] = topic
    return rule


def read_document(paragraphs: list[str]) -> dict:
    definition = firm_definition(paragraphs)
    order, order_quote = precedence(paragraphs)
    rules = []
    for text in paragraphs:
        numbered = NUMBERED.match(text)
        number, body = numbered.groups() if numbered else ("no number", text)
        low = body.lower()
        if not numbered and not re.search(r"\b(must|shall)\b", low):
            continue
        defines = re.search(r"[\"“][\w -]+[\"”] (means|includes)", low) or re.search(r"differ|conflict|inconsisten", low)
        if defines and not re.search(DUTY, low):
            continue
        rules.append(read_rule(number, body, bool(definition)))
    return {"rules": rules, "definition": definition, "precedence": order, "precedence_quote": order_quote}
