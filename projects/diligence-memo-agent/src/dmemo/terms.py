"""Term schema: what to look for, in which document types, and how a value is read."""

import re
from dataclasses import dataclass

LEASE = ("ground_lease", "lease_amendment")


def _rx(p: str) -> re.Pattern:
    return re.compile(p.replace(" ", r"\s+"), re.I)


@dataclass(frozen=True)
class Term:
    key: str
    label: str
    section: str
    dtypes: tuple[str, ...]
    query: str
    pattern: re.Pattern
    fmt: str = "{v}"
    topic: re.Pattern | None = None
    chain: bool = False
    aliases: tuple[str, ...] = ()
    eval_type: str = ""


def T(key, label, section, dtypes, query, pattern, fmt="{v}", topic=None, chain=False,
      aliases=(), eval_type=""):
    return Term(key, label, section, dtypes, query, _rx(pattern), fmt,
                _rx(topic) if topic else None, chain, aliases, eval_type)


TERMS: list[Term] = [
    T("ground_rent", "Ground rent per acre per year", "Site control", LEASE, "ground rent per acre per year",
      r"ground rent (?:of|is) (?P<v>\$[\d,]+(?:\.\d+)?) per acre per year", topic=r"ground rent", chain=True,
      aliases=("ground rent", "rent per acre", "lease rent")),
    T("lease_term", "Lease term", "Site control", LEASE, "term of this lease years",
      r"Term of this Lease shall be (?P<v>\d+) years", "{v} years", topic=r"Term of this Lease", chain=True,
      aliases=("lease term", "term of the lease", "how long is the lease")),
    T("landowner_termination", "Landowner termination right (cure period)", "Site control", LEASE,
      "landowner may terminate lease days notice",
      r"terminate this Lease[^.]*?(?P<v>\d+) days", "{v} days", topic=r"terminate this Lease", chain=True,
      aliases=("landowner terminate", "termination right", "terminate the lease")),
    T("premises_acres", "Premises size", "Site control", ("ground_lease",), "premises acres",
      r"approximately (?P<v>\d+) acres", "{v} acres", aliases=("how many acres", "premises size")),
    T("assignment_consent", "Assignment needs landowner consent", "Site control", ("ground_lease",),
      "assignment consent landowner", r"may not assign this Lease without Landowner's (?P<v>prior written consent)",
      aliases=("assign the lease", "assignment")),
    T("purchase_option", "Tenant option to purchase the land", "Site control", LEASE, "option to purchase premises",
      r"(?P<v>option to purchase|purchase option)", aliases=("option to purchase", "purchase the land", "purchase option"),
      eval_type="ground_lease"),
    T("ic_capacity", "Interconnection capacity", "Interconnection", ("interconnection",),
      "maximum capacity MW point of interconnection", r"maximum capacity of (?P<v>\d+(?:\.\d+)?) MW", "{v} MW",
      aliases=("interconnection capacity", "capacity", "how many mw")),
    T("ic_security", "Network upgrade security", "Interconnection", ("interconnection",),
      "security network upgrades letter of credit", r"security of (?P<v>\$[\d,]+)",
      aliases=("network upgrade security", "interconnection security", "interconnection deposit")),
    T("ic_cod_deadline", "Commercial operation deadline", "Interconnection", ("interconnection",),
      "commercial operation on or before terminate",
      r"Commercial Operation must be achieved on or before (?P<v>[A-Z][a-z]+ \d{1,2}, \d{4})",
      aliases=("commercial operation deadline", "cod deadline")),
    T("ic_withdrawal_penalty", "Withdrawal penalty", "Interconnection", ("interconnection",),
      "withdrawal penalty fee", r"withdrawal (?:penalty|fee)[^.]*?(?P<v>\$[\d,]+)",
      aliases=("withdrawal penalty", "withdrawal fee")),
    T("ppa_price", "Offtake price per MWh", "Offtake", ("ppa",), "contract price per MWh delivered energy",
      r"Contract Price of (?P<v>\$[\d,]+(?:\.\d+)?) per MWh", "{v}/MWh",
      aliases=("ppa price", "price per mwh", "contract price")),
    T("ppa_term", "Offtake delivery term", "Offtake", ("ppa",), "delivery term years",
      r"Delivery Term is (?P<v>\d+) years", "{v} years", aliases=("ppa term", "delivery term")),
    T("ppa_curtailment_cap", "Curtailment cap", "Offtake", ("ppa",), "curtailment cap hours",
      r"curtailment[^.]*?(?P<v>\d+\s*(?:hours|percent|%))", aliases=("curtailment cap", "curtailment limit")),
    T("permit_commence", "Permit: construction must start within", "Permits", ("permit",),
      "permit expire construction commences", r"commences within (?P<v>\d+) months", "{v} months",
      aliases=("permit expir", "construction start deadline")),
    T("decommissioning_bond", "Decommissioning bond amount", "Permits", ("permit", "ground_lease"),
      "decommissioning bond security amount", r"decommissioning[^.]*?bond[^.]*?(?P<v>\$[\d,]+)",
      aliases=("decommissioning bond", "decommissioning security"), eval_type="permit"),
    T("lien_amount", "Deed of trust amount", "Title", ("title",), "deed of trust securing lender",
      r"Deed of Trust securing (?P<v>\$[\d,]+)", aliases=("deed of trust", "mortgage", "lien")),
    T("easement_width", "Pipeline easement width", "Title", ("title",), "pipeline easement feet width",
      r"easement (?P<v>\d+) feet", "{v} feet", aliases=("easement width", "pipeline easement")),
]
BY_KEY = {t.key: t for t in TERMS}
