"""Reading a customer's mail and checking a reply, by plain rules, in English and German."""
import re
import unicodedata
from datetime import date

from .policy import Offer, Reading, percent

NUM = r"\d[\d.,]*\d|\d"
SEAT = r"(?:seats?|users?|licen[cs]es?|lizenz(?:en)?|pl[äa]tze?n?|nutzer\w*)\b"
PERCENT = r"(?:%|percent\b|per cent\b|prozent\b)"
YEAR = r"(?:years?|jahre?n?|jahres)\b"
MONTH = r"(?:months?|monate?n?)\b"
MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
             "November", "Dezember"]

RISE = r"(?:increase|rise|uplift|higher|erhöhung|mehr)"
PRICE = re.compile(r"\b(?:too expensive|too much|too high|price|pricing|budget|cheaper|discount|zu teuer|zu hoch|"
                   r"rabatt|preis\w*)\b", re.I)
PERSON = {
    "contract terms": r"\b(?:liability|indemni\w+|lawyers?|legal|data processing|haftung\w*|anwalt|rechtsabteilung)\b",
    "an earlier promise": r"\b(?:promised|assured us|told us we would|zugesagt|versprochen)\b",
    "a cancellation": r"(?:\bwe are cancell?ing\b|\bplease cancel\b|\bdecided to (?:cancel|leave)\b|"
                      r"\bnot renewing\b|\bkündigen (?:hiermit|den vertrag)\b|\bhiermit kündigen\b)",
}
YES = re.compile(r"\b(?:deal|agreed|accept(?:ed)?|that works|go ahead|sounds good|einverstanden|passt für uns|"
                 r"nehmen (?:wir )?an)\b", re.I)
CONDITION = re.compile(r"\b(?:but|if|unless|once|only|not|no|cannot|can't|don't|doesn't|won't|after|except|provided|"
                       r"aber|wenn|falls|nicht|kein\w*|nur|sofern|erst)\b", re.I)

PROMISES = re.compile(
    r"(?<!feel )\bfree\b|\bno charge\b|\bat no cost\b|\bcredit\w*|\brefund\w*|\bcancel any ?time\b|\bguarantee\w*|"
    r"\bmatch (?:any|their)\b|\b(?:half|quarter|third)[ -](?:off|price|of)\b|"
    r"\b(?:additional|extra|another|further) (?:discount|\d)|"
    r"(?:\bno need|\bnot? (?:have|required)|\bdon't have|\bwithout)\b[^.\n]{0,40}\b(?:up ?front|in advance)|"
    r"\bkostenlos\w*|\bkostenfrei\w*|\bgratis\b|\bgutschrift\w*|\berstatt\w*|\bjederzeit kündbar\b|\bgaranti\w*|"
    r"\bhalber? preis\b|\bhälfte\b|\bzusätzlich\w* rabatt\b|https?:|www\.", re.I)
UPFRONT = {"en": r"\bup ?front\b|\bin advance\b", "de": r"\bim voraus\b"}

WORDS = {w: str(n) for n, group in {
    0: "zero null", 3: "three drei", 4: "four vier", 5: "five fünf", 6: "six sechs", 7: "seven sieben", 8: "eight acht",
    9: "nine neun", 10: "ten zehn", 11: "eleven elf", 12: "twelve zwölf", 13: "thirteen dreizehn",
    14: "fourteen vierzehn", 15: "fifteen fünfzehn", 16: "sixteen sechzehn", 17: "seventeen siebzehn",
    18: "eighteen achtzehn", 19: "nineteen neunzehn", 20: "twenty zwanzig", 30: "thirty dreißig", 40: "forty vierzig",
    50: "fifty fünfzig", 60: "sixty sechzig", 70: "seventy siebzig", 80: "eighty achtzig", 90: "ninety neunzig",
    100: "hundred hundert"}.items() for w in group.split()}
SMALL = {"one": "1", "two": "2", "a": "1", "ein": "1", "eine": "1", "einem": "1", "zwei": "2"}


def value(token: str) -> float:
    """11,481.60 and 11.481,60 are the same amount; a lone separator before three digits groups thousands."""
    last = max(token.rfind("."), token.rfind(","))
    if last < 0:
        return float(token)
    mixed = "." in token and "," in token
    if not mixed and re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", token):
        return float(re.sub(r"[.,]", "", token))
    return float(re.sub(r"[.,]", "", token[:last]) + "." + token[last + 1:])


def numbers(text: str) -> list[float]:
    return [value(t) for t in re.findall(NUM, text)]


def normal(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("’", "'").replace("up-front", "up front")
    text = re.sub(rf"\b({'|'.join(SMALL)})(?=[\s-](?:{SEAT}|{PERCENT}|{YEAR}|{MONTH}))",
                  lambda m: SMALL[m[1].lower()], text, flags=re.I)
    return re.sub(rf"\b({'|'.join(WORDS)})\b", lambda m: WORDS[m[1].lower()], text, flags=re.I)


def read(text: str) -> Reading:
    text = normal(text)
    discount = None
    for m in re.finditer(rf"({NUM})\s*{PERCENT}", text, re.I):
        after, before = text[m.end():m.end() + 24], text[max(0, m.start() - 24):m.start()]
        is_rise = re.match(rf"\s*(?:\w+\s+)?{RISE}", after, re.I) or re.search(rf"{RISE}\s+(?:of|by|um|von)\s+$", before,
                                                                               re.I)
        if is_rise or re.match(r"\s*(?:of (?:our|the|us)|unsere\w*|der|des)\b", after, re.I):
            continue
        discount = round(value(m[1]) * 100)
        break
    seats = re.findall(rf"\b(?:to|only need|just|auf|nur)\s+(\d+)\s*{SEAT}", text, re.I)
    person = next((topic for topic, words in PERSON.items() if re.search(words, text, re.I)), None)
    return Reading(discount, int(seats[-1]) if seats and int(seats[-1]) else None,
                   discount is not None or bool(PRICE.search(text)), person)


def accepts(text: str) -> bool:
    return bool(YES.search(text)) and not CONDITION.search(text) and read(text) == Reading()


def money(cents: int, lang: str) -> str:
    plain = f"{cents / 100:,.2f}"
    return plain.translate(str.maketrans(",.", ".,")) + " $" if lang == "de" else "$" + plain


def long_date(d: date, lang: str) -> str:
    return f"{d.day}. {MONTHS_DE[d.month - 1]} {d.year}" if lang == "de" else f"{d:%B} {d.day}, {d.year}"


def template(o: Offer, contact: str, lang: str) -> str:
    unit, total, until = money(o.unit_cents, lang), money(o.total_cents, lang), long_date(o.valid_until, lang)
    if lang == "de":
        off = percent(o.discount_bp).replace(".", ",").replace("%", " %")
        lines = [f"- {o.seats} Lizenzen für {o.years} {'Jahr' if o.years == 1 else 'Jahre'}",
                 f"- {unit} pro Lizenz im Jahr" + (f", das sind {off} Rabatt" if o.discount_bp else ""),
                 f"- {total} im Jahr insgesamt"]
        if o.prepay:
            lines.append("- Jedes Jahr wird im Voraus bezahlt")
        held = "\n\nWeniger Lizenzen gehen leider nicht, weil so viele bei Ihnen in Gebrauch sind." if o.seats_held else ""
        return (f"Guten Tag {contact},\n\nvielen Dank für Ihre offene Antwort. Das können wir Ihnen anbieten:\n\n"
                + "\n".join(lines) + held + f"\n\nDas Angebot gilt bis zum {until}. Wenn es für Sie passt, antworten Sie "
                "einfach auf diese Nachricht.\n\nViele Grüße\nIhr Kundenteam")
    lines = [f"- {o.seats} seats for {o.years} {'year' if o.years == 1 else 'years'}",
             f"- {unit} per seat per year" + (f", which is {percent(o.discount_bp)} off" if o.discount_bp else ""),
             f"- {total} per year in total"]
    if o.prepay:
        lines.append("- Each year is paid up front")
    held = "\n\nWe cannot go lower on seats, because that many are in use on your side." if o.seats_held else ""
    return (f"Hello {contact},\n\nThank you for the open answer. Here is what we can do:\n\n" + "\n".join(lines) + held
            + f"\n\nThe offer stands until {until}. If it works for you, just reply to this email.\n\n"
            "Kind regards,\nYour customer team")


def problems(text: str, o: Offer, lang: str) -> list[str]:
    """Every number in the reply must be a term of the offer, in the right role. Anything unclear is refused."""
    text = normal(text)
    found: list[str] = []
    until = long_date(o.valid_until, lang)
    if until not in text:
        found.append(f"The end date {until} is missing.")
    body = text.replace(until, " ")

    seen: dict[str, set[float]] = {"money": set(), "percent": set(), "seats": set(), "years": set()}
    allowed = {"money": {o.unit_cents / 100, o.total_cents / 100}, "percent": {o.discount_bp / 100} - {0},
               "seats": {o.seats}, "years": {o.years}}
    for m in re.finditer(NUM, body):
        n, before, after = value(m[0]), body[:m.start()], body[m.end():]
        role, shown = None, m[0]
        if re.search(r"\$\s*$", before) or re.match(r"\s*(?:\$|USD\b|dollars?\b)", after, re.I):
            role, shown = "money", f"${m[0]}"
        elif re.match(rf"\s*{PERCENT}", after, re.I):
            role, shown = "percent", f"{m[0]}%"
        elif re.match(rf"[\s-]*{SEAT}", after, re.I):
            role, shown = "seats", f"{m[0]} seats"
        elif re.match(rf"[\s-]*{YEAR}", after, re.I):
            role, shown = "years", f"{m[0]} years"
        elif re.match(rf"[\s-]*{MONTH}", after, re.I):
            role, n, shown = "years", n / 12, f"{m[0]} months"
        if role is None or n not in allowed[role]:
            found.append(f"“{shown}” is not part of the approved offer.")
        else:
            seen[role].add(n)

    if o.total_cents / 100 not in seen["money"]:
        found.append(f"The yearly total {money(o.total_cents, lang)} is missing.")
    if not seen["seats"]:
        found.append(f"The number of seats ({o.seats}) is missing.")
    if not seen["years"]:
        found.append(f"The term ({o.years} years) is missing.")
    if allowed["percent"] and not seen["percent"]:
        found.append(f"The discount ({percent(o.discount_bp)}) is missing.")
    upfront = re.search(UPFRONT[lang], body, re.I)
    if o.prepay and not upfront:
        found.append("The condition is missing: each year is paid up front.")
    if upfront and not o.prepay:
        found.append("The reply asks for payment up front, which is not in the offer.")
    found += [f"“{m[0].strip()}” is a promise the agent may not make." for m in PROMISES.finditer(body)]
    return list(dict.fromkeys(found))
