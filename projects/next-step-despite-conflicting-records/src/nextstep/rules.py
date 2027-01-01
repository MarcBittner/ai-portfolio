"""The step is chosen here and nowhere else: one table, read from the top, first row that holds."""

from __future__ import annotations

from dataclasses import dataclass

from . import TODAY

STEPS = ("call", "mail", "answer", "wait", "pass", "close", "ask")

# (when, step, why). `when` names a test in _TESTS.
TABLE = (
    ("a call cannot be tied to one of two sister firms", "ask", "Two firms share a web domain; nothing is joined."),
    ("somebody on a call is not identified", "ask", "Nobody knows who said it."),
    ("the best proof and a later typed entry differ", "ask", "A colleague may know more than the proof."),
    ("the buyer has said no", "close", "There is nothing left to sell."),
    ("the parent company buys", "pass", "A colleague owns the parent company."),
    ("nobody is known to decide", "ask", "There is nobody to contact."),
    ("a question of theirs is unanswered", "answer", "Answer before anything else."),
    ("they asked to wait until a later day", "wait", "They named the day."),
    ("they said no to mail", "call", "Mail is ruled out, so phone."),
    ("they asked to get things in writing", "mail", "They prefer mail."),
    ("nothing above applies", "call", "Nothing stands in the way of a call."),
)
_ASK_FACTS = ("contact", "wait_until", "deal", "buys")


@dataclass
class Decision:
    step: str
    person: str | None
    until: str | None
    rule: int
    used: list[str]  # the facts that led here


def believed(claims: list[dict]) -> dict[tuple[str, str], dict]:
    return {(c["fact"], c["person_key"]): c for c in claims if c["rank"] == 1}


def refused_mail(claims: list[dict]) -> set[str]:
    return {c["about"] for c in claims if c["fact"] == "no_mail" and c["mail_refused"]}


def decide(claims: list[dict]) -> Decision:
    facts = {key[0]: c for key, c in believed(claims).items() if not key[1]}

    def value(fact):
        return facts[fact]["value"] if fact in facts else None

    contact = value("contact")
    wait = value("wait_until")
    question = value("question")
    asker = facts["question"]["about"] if "question" in facts else None
    unknown = [c for c in claims if not c["known_speaker"]]
    unsettled = [f for f in _ASK_FACTS if f in facts and facts[f]["unsettled"]]
    tests = (
        any(c["fact"] == "which_firm" for c in claims),
        bool(unknown),
        bool(unsettled),
        value("deal") == "over",
        value("buys") == "group",
        contact is None,
        question not in (None, "none"),
        bool(wait) and wait > TODAY.isoformat(),
        contact in refused_mail(claims),
        any(c["fact"] == "channel" and c["rank"] == 1 and c["value"] == "mail" for c in claims),
        True,
    )
    rule = tests.index(True)
    step = TABLE[rule][1]
    person = {"ask": None, "pass": None, "answer": asker or contact}.get(step, contact)
    used = [["which_firm"], sorted({c["fact"] for c in unknown}), unsettled, ["deal"], ["buys"], [], ["question"],
            ["wait_until"], ["no_mail"], ["channel"], []][rule]
    return Decision(step, person, wait if step == "wait" else None, rule, ["contact", *used])
