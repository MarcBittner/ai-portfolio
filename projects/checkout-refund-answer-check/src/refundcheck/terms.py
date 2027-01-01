"""Three made-up sets of refund protection terms, each in an old and a new version.

A version is chosen from country, product and day of purchase before anything is searched.
"""

from dataclasses import dataclass
from datetime import date

SETS = {
    ("United States", "tickets"): "us-tickets",
    ("United Kingdom", "tickets"): "uk-tickets",
    ("United States", "trip"): "us-trips",
}
STARTS = {
    "us-tickets": (date(2025, 1, 1), date(2026, 10, 1)),
    "uk-tickets": (date(2025, 1, 1), date(2026, 9, 1)),
    "us-trips": (date(2025, 1, 1), date(2026, 11, 1)),
}
NAMES = {
    "us-tickets": "US ticket terms",
    "uk-tickets": "UK ticket terms",
    "us-trips": "US trip terms",
}
# What differs between sets and between the old (0) and new (1) version.
DAYS = {"us-tickets": (30, 60), "uk-tickets": (28, 45), "us-trips": (60, 90)}
HOURS = {"us-trips": (12, 6)}
WORDINGS = {
    "short": "Short and friendly",
    "condition": "With the condition",
    "full": "With the condition and what is not paid",
}


@dataclass(frozen=True)
class Sentence:
    key: str
    text: str
    says: frozenset[str]


@dataclass(frozen=True)
class Clause:
    ref: str
    set_id: str
    version: int
    number: str
    title: str
    text: str
    subjects: tuple[str, ...]
    sentences: tuple[Sentence, ...]


@dataclass(frozen=True)
class Version:
    set_id: str
    version: int
    starts: date
    name: str
    clauses: tuple[Clause, ...]

    @property
    def label(self) -> str:
        return f"{self.name} from {self.starts.day} {self.starts:%B %Y}"


def _s(key: str, text: str, *says: str) -> Sentence:
    return Sentence(key, text, frozenset(says))


def illness_sentence(set_id: str, wording: str) -> Sentence:
    get = "you can claim" if set_id != "us-tickets" else "the program refunds"
    friendly = {
        "us-tickets": "Yes! If someone gets too ill or hurt to go, you can get {amount} back.",
        "uk-tickets": "Yes! If someone is too poorly or hurt to go, you can get {amount} back.",
        "us-trips": "Yes! If someone gets too ill or hurt to travel, you can get {amount} back.",
    }[set_id]
    verb = "travelling" if set_id == "us-trips" else "going"
    head = f"If someone is too ill or hurt to {'travel' if set_id == 'us-trips' else 'go'}"
    with_condition = f"{head} and a doctor has advised against {verb}, {get} {{amount}}"
    with_condition += " back." if set_id != "us-tickets" else "."
    if wording == "short":
        return _s("illness", friendly, "pays:illness")
    if wording == "condition":
        return _s("illness", with_condition, "pays:illness", "doctor")
    full = with_condition[:-1] + "; an illness or injury already known on {bought} is not paid."
    return _s("illness", full, "pays:illness", "doctor", "known")


def _clauses(set_id: str, v: int) -> tuple[Clause, ...]:
    insured = set_id != "us-tickets"
    trip = set_id == "us-trips"
    go = "travelling" if trip else "going"
    start = "the trip starts" if trip else "the event starts"
    days = DAYS[set_id][v]
    paid = "the prepaid price of the trip" if trip else ("the ticket price and the booking fee" if v else "the ticket price")
    has_transport = set_id != "us-tickets" or v == 1
    has_jury = set_id == "us-tickets" or v == 1
    listed = ["illness or injury"]
    if has_transport:
        listed.append("a delayed journey" if trip else "a public transport breakdown")
    if has_jury:
        listed.append("jury service")
    out: list[Clause] = []

    def add(number, title, text, subjects, *sentences):
        ref = f"{set_id}/{v}/{number}"
        out.append(Clause(ref, set_id, v, number, title, text, tuple(subjects), tuple(sentences)))

    if insured:
        add("1", "What this is", "The refund protection is a policy of insurance.", ["what_is_it"],
            _s("what", "This refund protection is insurance.", "what"))
    else:
        add("1", "What this is",
            "The refund protection is a refund program run by the ticket shop. It is not insurance.",
            ["what_is_it"],
            _s("what", "This refund protection is a refund program run by the ticket shop, not insurance.", "what"))
    add("2", "Reasons that are paid",
        f"Only these reasons are paid: {', '.join(listed)}. No other reason is paid.",
        ["other_reason", "amount"],
        _s("only", "Only the reasons listed in the terms are paid.", "only"),
        _s("other", "Your reason is not one of the listed ones, so it is not paid.", "no:other"))
    add("3", "Illness or injury",
        f"We pay {paid} when a person is too ill or injured for {go}, and only when a doctor has advised "
        f"against {go} before {start}.",
        ["illness", "amount"],
        _s("doctor", f"A doctor must have advised against {go}, before {start}.", "doctor"))
    if has_transport:
        if trip:
            text = (f"We pay {paid} when a delay of {HOURS[set_id][v]} hours or more stops the journey, and only "
                    "when the carrier confirms the delay in writing.")
            pays = f"If a delay of {HOURS[set_id][v]} hours or more stops your journey, you can claim {{amount}} back."
        else:
            text = (f"We pay {paid} when a public transport breakdown stops arrival in time, and only when the "
                    "transport company confirms the breakdown in writing.")
            get = "you can claim {amount} back." if insured else "the program refunds {amount}."
            pays = "If a public transport breakdown stops you reaching {event} in time, " + get
        who = "carrier" if trip else "transport company"
        what = "delay" if trip else "breakdown"
        add("4", "Delayed journey" if trip else "Transport breakdown", text, ["transport", "amount"],
            _s("transport", pays, "pays:transport"),
            _s("proof", f"The {who} must confirm the {what} in writing.", "proof"))
    if has_jury:
        add("5", "Jury service",
            f"We pay {paid} when a court calls a named person for jury service on the day, and only when the "
            "summons arrives after the day of purchase.",
            ["jury", "amount"],
            _s("jury", ("If a court calls you for jury service on that day, "
                        + ("you can claim {amount} back." if insured else "the program refunds {amount}.")), "pays:jury"),
            _s("after", "The court summons must arrive after {bought}, the day you bought.", "after"))
    add("6", "Who is covered", "Only people named on the order are covered.", ["people", "illness", "jury"],
        _s("named", "This counts only for people named on your order.", "named"),
        _s("unnamed", "Someone who is not named on your order is not covered.", "named", "no:unnamed"))
    add("7", "Known before purchase",
        "An illness or injury already known on the day of purchase is not paid.", ["known", "illness"],
        _s("known", "An illness or injury already known on {bought}, the day you bought, is not paid.", "known"))
    seller = "trip seller" if trip else "organizer"
    thing = "trip" if trip else "event"
    add("8", f"Cancelled {thing}",
        f"We do not pay when the {seller} cancels or moves the {thing}. The {seller} handles that refund.",
        ["organiser"],
        _s("organiser", f"The protection does not pay if the {seller} cancels or moves {{event}}; "
                        f"the {seller} handles that refund.", "no:organiser"))
    add("9", "Change of mind", "A change of mind is not paid.", ["mind"],
        _s("mind", "The protection does not pay if you change your mind.", "no:mind"))
    add("10", "Time to claim", f"A claim must reach us within {days} days after the date booked.", ["deadline"],
        _s("window", "You have {days} days after {event_date} to make a claim.", "window"))
    return tuple(out)


VERSIONS = {
    (set_id, v): Version(set_id, v, STARTS[set_id][v], NAMES[set_id], _clauses(set_id, v))
    for set_id in STARTS
    for v in (0, 1)
}


def version_for(country: str, product: str, bought: date) -> Version:
    set_id = SETS[(country, product)]
    starts = STARTS[set_id]
    if bought < starts[0]:
        raise LookupError("No version of these terms was in force on that day.")
    return VERSIONS[(set_id, 1 if bought >= starts[1] else 0)]
