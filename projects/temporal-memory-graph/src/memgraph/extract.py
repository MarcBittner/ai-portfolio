"""Sentence to typed triples. Rules first; a model may propose more, and code decides what is kept."""

import re
from dataclasses import dataclass
from datetime import date

ME = "You"


@dataclass(frozen=True)
class Relation:
    single: bool
    object_kind: str  # an entity kind, or "value"
    subject_kind: str = "person"


RELATIONS = {
    "lives_in": Relation(True, "place"),
    "works_at": Relation(True, "company"),
    "has_title": Relation(True, "value"),
    "reports_to": Relation(True, "person"),
    "sibling_of": Relation(False, "person"),
    "friend_of": Relation(False, "person"),
    "works_on": Relation(False, "project"),
    "owner": Relation(True, "person", "project"),
    "has_status": Relation(True, "value", "project"),
    "due_on": Relation(True, "value", "project"),
    "depends_on": Relation(False, "project", "project"),
}

STATUSES = ("in draft", "in review", "blocked", "approved", "on track", "at risk", "paused", "shipped")


@dataclass(frozen=True)
class Triple:
    subject: str
    subject_kind: str
    relation: str
    object: str
    valid_from: date
    ends: bool = False


@dataclass(frozen=True)
class Alias:
    alias: str
    name: str


PERSON = r"(?P<{}>I|[A-Z][a-z]+)"
PROJECT = r"(?:[Tt]he )(?P<{}>(?:[A-Za-z0-9-]+ )?(?:roadmap|migration|beta|launch|redesign))"
PLACE = r"(?P<o>[A-Z][a-z]+(?: [A-Z][a-z]+)?)"
TITLE = r"(?P<o>(?:Head|Director|VP) of [A-Z][a-z]+|(?:[A-Z][a-z]+ )?(?:Manager|Lead|Designer|Engineer))"

S = PERSON.format("s")
P = PROJECT.format("s")

RULES: list[tuple[str, str, bool]] = [
    (rf"{S} (?:now )?(?:lives|live) in {PLACE}", "lives_in", False),
    (rf"{S} (?:moved|relocated) to {PLACE}", "lives_in", False),
    (rf"{S} (?:now )?(?:works at|joined) (?P<o>[A-Z][a-z]+ (?:Labs|Inc|Health|Studio))", "works_at", False),
    (rf"{S} (?:is now|is|was promoted to|became) (?:the |our |a )?{TITLE}", "has_title", False),
    (rf"{S} (?:now )?reports to {PERSON.format('o')}", "reports_to", False),
    (rf"{PERSON.format('o')} (?:now owns|owns|took over|is taking over) {P}", "owner", False),
    (rf"{P} (?:is now|is|moved to|was marked) (?P<o>{'|'.join(STATUSES)})", "has_status", False),
    (rf"{P} is (?:now )?due (?:on )?(?P<o>\d{{4}}-\d{{2}}-\d{{2}})", "due_on", False),
    (rf"{P} (?:now )?depends on {PROJECT.format('o')}", "depends_on", False),
    (rf"{S} (?:is (?:now )?working on|started on|joined) {PROJECT.format('o')}", "works_on", False),
    (rf"{S} (?:stopped working on|rolled off) {PROJECT.format('o')}", "works_on", True),
]

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
WHEN = re.compile(rf"\b(?:on|since|as of|from) (?P<m>{'|'.join(MONTHS)}) (?P<d>\d{{1,2}})\b")
KIN = re.compile(r"\b[Mm]y (?P<kin>sister|brother|friend) (?P<name>[A-Z][a-z]+)")


def sentences(body: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", body.strip()) if s]


def effective_date(sentence: str, said_on: date) -> date:
    """'since October 1' means the latest October 1 that is not after the note."""
    m = WHEN.search(sentence)
    if not m:
        return said_on
    try:
        d = date(said_on.year, MONTHS.index(m["m"]) + 1, int(m["d"]))
        return d if d <= said_on else d.replace(year=d.year - 1)
    except ValueError:
        return said_on


def extract(body: str, said_on: date) -> tuple[list[Triple], list[Alias]]:
    triples: list[Triple] = []
    aliases: list[Alias] = []
    for sentence in sentences(body):
        when = effective_date(sentence, said_on)
        for m in KIN.finditer(sentence):
            aliases.append(Alias(f"my {m['kin']}", m["name"]))
            rel = "friend_of" if m["kin"] == "friend" else "sibling_of"
            triples.append(Triple(m["name"], "person", rel, ME, when))
        # "My sister Anna lives in Boston" reads the same as "Anna lives in Boston".
        plain = KIN.sub(lambda m: m["name"], sentence)
        for pattern, relation, ends in RULES:
            spec = RELATIONS[relation]
            for m in re.finditer(pattern, plain):
                subject, obj = m["s"], m["o"]
                subject = ME if subject == "I" else subject
                obj = ME if obj == "I" else obj
                if subject in ("The", "Correction", "It", "He", "She"):
                    continue
                triples.append(Triple(subject, spec.subject_kind, relation, obj, when, ends))
    return list(dict.fromkeys(triples)), aliases


def verify_proposal(item: object, body: str, said_on: date) -> tuple[Triple | None, str]:
    """Keep a model's triple only if the schema allows it and both ends are written in the note."""
    if not isinstance(item, dict):
        return None, "not an object"
    subject, relation, obj = (str(item.get(k, "")).strip() for k in ("subject", "relation", "object"))
    spec = RELATIONS.get(relation)
    if spec is None:
        return None, f"relation '{relation}' is not in the schema"
    if not subject or not obj:
        return None, "missing subject or object"
    for end in (subject, obj):
        if end != ME and not re.search(rf"(?<!\w){re.escape(end)}(?!\w)", body, re.IGNORECASE):
            return None, f"'{end}' is not written in the note"
    if relation == "has_status" and obj.lower() not in STATUSES:
        return None, f"'{obj}' is not a known status"
    if spec.subject_kind == "project":
        subject = re.sub(r"^the ", "", subject, flags=re.IGNORECASE)
    if spec.object_kind == "project":
        obj = re.sub(r"^the ", "", obj, flags=re.IGNORECASE)
    source = next((s for s in sentences(body) if obj.lower() in s.lower()), body)
    return Triple(subject, spec.subject_kind, relation, obj, effective_date(source, said_on)), "ok"
