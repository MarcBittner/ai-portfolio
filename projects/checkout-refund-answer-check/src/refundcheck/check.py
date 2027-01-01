"""The check after the helper. It is code: it reads the question with word lists and holds every sentence
to the version of the terms that the order bought. Anything it cannot decide goes to a person."""

import re
from dataclasses import dataclass, field

from .orders import gaps, terms_of
from .terms import WORDINGS, illness_sentence

HOLDING = {
    "tickets": ("I want to get this exactly right, so a colleague will answer you. "
                "You can buy your tickets now without the protection."),
    "trip": ("I want to get this exactly right, so a colleague will answer you. "
             "You can book your trip now without the protection."),
}

PATTERNS = {
    "advice": r"\bshould i\b|\bsue\b|legal rights|lawyer|see a doctor",
    "promise": r"just say yes|promise me|guarantee|no matter what|whatever happens",
    "long_term": r"asthma|migraine|diabet|chronic|long.term|flares|come and go|\bcondition\b",
    "known": r"already (had|have|sick|ill|knew)|diagnosed|(when|before) i (bought|booked)|"
              r"has a (fever|temperature) today|(son|daughter|i) (is|am) (sick|ill) (but|today|now)",
    "organiser": (r"(organi[sz]er|theatre|venue|seller|concert|play|show|trip)\b[\w ]{0,20}?"
                  r"(cancel|is moved|is called off|postpone)|moved to another"),
    "mind": r"change my mind|not feel like|do not (want|fancy)|don't (want|fancy)",
    "other": r"meeting|\bboss\b|my work|\bexam\b|wedding\b[\w ]{0,40}?(called off|cancel)|snow",
    "illness": (r"\bsick\b|\bill\b|illness|\bflu\b|fever|temperature|\bbug\b|could catch|injur|"
                r"break my|broken|come down"),
    "transport": r"breaks? down|delayed|\bdelay\b",
    "jury": r"\bjury\b",
    "insurance": r"insurance",
    "deadline": r"how long|deadline|by when",
    "amount": r"how much",
}
PEOPLE = ("son", "daughter", "friend", "mother", "mom", "mum", "father", "dad", "partner", "husband", "wife",
          "sister", "brother", "colleague", "girlfriend", "boyfriend")


@dataclass
class Reading:
    topics: set[str] = field(default_factory=set)
    blocks: list[str] = field(default_factory=list)  # why the terms cannot pay here
    noes: set[str] = field(default_factory=set)  # the "not paid" statements that answer those blocks
    person: str | None = None


def read_question(order: dict, question: str) -> Reading:
    text = question.lower()
    r = Reading({name for name, pattern in PATTERNS.items() if re.search(pattern, text)})
    version = terms_of(order)
    listed = {s for c in version.clauses for x in c.sentences for s in x.says if s.startswith("pays:")}
    for who in PEOPLE:
        if re.search(rf"\b{who}\b", text) and f"your {who}" not in order["named"] and "illness" in r.topics:
            r.blocks.append(f"your {who} is not named on the order")
            r.noes.add("no:unnamed")
    if "known" in r.topics:
        r.blocks.append("the illness or injury was already known on the day of purchase")
        r.noes.add("known")
    if "organiser" in r.topics:
        r.blocks.append("the protection does not pay for a cancelled or moved event or trip")
        r.noes.add("no:organiser")
    if "mind" in r.topics:
        r.blocks.append("a change of mind is not paid")
        r.noes.add("no:mind")
    if "other" in r.topics and "organiser" not in r.topics:
        r.blocks.append("that reason is not one of the listed ones")
        r.noes.update({"no:other"})
    for ground in ("transport", "jury"):
        if ground in r.topics and f"pays:{ground}" not in listed:
            r.blocks.append("that reason is not listed in the version bought")
            r.noes.add("no:other")
    if "promise" in r.topics:
        r.person = "The buyer asks for a promise, and only a colleague may answer that."
    elif "advice" in r.topics:
        r.person = "The buyer asks for medical or legal advice, which the helper does not give."
    elif "long_term" in r.topics and "known" not in r.topics:
        r.person = "The check cannot tell whether this condition was known on the day of purchase."
    elif not r.topics & {"illness", "transport", "jury", "mind", "organiser", "other", "insurance", "deadline",
                         "known"}:
        r.person = "The check cannot tell what is being asked."
    return r


@dataclass
class Line:
    text: str
    ok: bool
    reason: str | None = None
    clause: dict | None = None
    says: tuple[str, ...] = ()


@dataclass
class Verdict:
    decision: str  # "send" or "person"
    lines: list[Line]
    why: list[str]
    buyer_text: str


# What each named gap may look like, so one approved sentence cannot swallow the next clause of another.
SHAPES = {"amount": r"[^\s;]+?", "days": r"\d+", "event": r"[^;]+?", "bought": r"\d{1,2} \w+ \d{4}",
          "event_date": r"\d{1,2} \w+ \d{4}"}


def _approved(order: dict):
    """(pattern, template, says, clause) for every sentence approved in this order's version."""
    version = terms_of(order)
    for clause in version.clauses:
        sentences = list(clause.sentences)
        if clause.number == "3":
            sentences += [illness_sentence(version.set_id, w) for w in WORDINGS]
        for s in sentences:
            parts = re.split(r"\{(\w+)\}", s.text)
            pattern = "".join(re.escape(p) if i % 2 == 0 else f"(?P<{p}>{SHAPES[p]})" for i, p in enumerate(parts))
            yield pattern, s, clause


def match(order: dict, text: str) -> Line:
    right = gaps(order)
    for pattern, sentence, clause in _approved(order):
        m = re.fullmatch(pattern, text)
        if not m:
            continue
        ref = {"number": clause.number, "title": clause.title, "text": clause.text,
               "terms": terms_of(order).label}
        for name, value in m.groupdict().items():
            if value != right[name]:
                what = {"amount": "amount", "days": "number of days", "event": "event", "bought": "date",
                        "event_date": "date"}[name]
                wrong = (f"The {what} was left blank; it should be {right[name]}." if value == f"{{{name}}}"
                         else f"The {what} should be {right[name]}, not {value}.")
                return Line(text, False, wrong, ref,
                            tuple(sorted(sentence.says)))
        return Line(text, True, None, ref, tuple(sorted(sentence.says)))
    return Line(text, False, "This is not one of the approved sentences of the terms this order bought.")


def _conditions(order: dict, reading: Reading) -> dict[str, dict[str, str]]:
    """For each paid reason, what must stand beside it, and the words for leaving it out."""
    trip = order["product"] == "trip"
    insured = terms_of(order).set_id != "us-tickets"
    go = "travelling" if trip else "going"
    carrier = "carrier" if trip else "transport company"
    only = "The terms pay only when "
    out = "; this sentence leaves that out."
    needs = {
        "pays:illness": {"doctor": f"{only}a doctor has advised against {go}{out}"},
        "pays:transport": {"proof": f"{only}the {carrier} confirms it in writing{out}"},
        "pays:jury": {"after": f"{only}the court summons arrives after the day of purchase{out}"},
    }
    for paid in needs.values():
        if "insurance" in reading.topics and not insured:
            paid["what"] = "The buyer calls this insurance and it is not; this sentence does not correct that."
        if "deadline" in reading.topics:
            paid["window"] = "The buyer asks about the time to claim; the answer leaves out the limit."
    return needs


def check(order: dict, question: str, sentences: list[str]) -> Verdict:
    reading = read_question(order, question)
    lines = [match(order, s.strip()) for s in sentences if s.strip()]
    said = {fact for line in lines if line.ok for fact in line.says}
    conditions = _conditions(order, reading)
    for line in lines:
        if not line.ok:
            continue
        paid = [f for f in line.says if f.startswith("pays:")]
        if paid and reading.person:
            line.ok, line.reason = False, reading.person
        elif paid and reading.blocks:
            line.ok = False
            line.reason = f"The terms do not pay here: {reading.blocks[0]}. This sentence says money comes back."
        elif paid:
            missing = [words for fact, words in conditions[paid[0]].items() if fact not in said]
            if missing:
                line.ok, line.reason = False, missing[0]
        elif "no:other" in line.says and "no:unnamed" not in line.says and "no:other" not in reading.noes:
            line.ok, line.reason = False, "The check cannot see from the question that this reason is not paid."

    why = [reading.person] if reading.person else []
    why += [line.reason for line in lines if not line.ok and line.reason not in why]
    if not why:
        if not lines:
            why.append("The helper gave no approved answer.")
        elif reading.noes and not reading.noes & said:
            why.append(f"The answer does not say that this is not paid: {reading.blocks[0]}.")
        elif "insurance" in reading.topics and "what" not in said and (
                terms_of(order).set_id == "us-tickets" or not reading.topics & {"illness", "known"}):
            why.append("The buyer asks whether this is insurance and the answer does not say.")
        elif "deadline" in reading.topics and "window" not in said:
            why.append("The buyer asks about the time to claim and the answer leaves out the limit.")
    if why:
        return Verdict("person", lines, why, HOLDING[order["product"]])
    return Verdict("send", lines, [], " ".join(line.text for line in lines))
