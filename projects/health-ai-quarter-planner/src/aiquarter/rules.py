"""May this work use this data in this way? Every clause that reaches it is checked, through every table in between."""
import math
from dataclasses import asdict, dataclass, field
from datetime import timedelta

from .models import PURPOSE_NAMES, WEEKS, Agreement, Portfolio, Rule, Work

DEFAULT_CELL = 11
DEFAULT_NOTICE_DAYS = 30


@dataclass
class Finding:
    rule: Rule
    agreement: str
    agreement_name: str
    owner: str
    level: str  # stop | wait
    text: str
    ask: str
    path: list[str]
    quote: str = ""
    weeks: int = 0
    holds: str = "build"  # what has to wait for the answer: build | live
    refused: bool = False

    def dict(self) -> dict:
        return asdict(self)


@dataclass
class Source:
    agreement: Agreement
    path: list[str] = field(default_factory=list)


def wait_weeks(a: Agreement) -> int:
    days = DEFAULT_NOTICE_DAYS if a.terms.notice_days is None else a.terms.notice_days
    return math.ceil(days / 7)


def sources(w: Work, p: Portfolio) -> list[Source]:
    """Each agreement behind the work's tables, once, with the shortest way the data travels."""
    tables, agreements = {t.id: t for t in p.tables}, {a.id: a for a in p.agreements}
    found: dict[str, Source] = {}
    queue = [(u.table, [tables[u.table].name]) for u in w.uses]
    seen = set()
    while queue:
        tid, path = queue.pop(0)
        if tid in seen:
            continue
        seen.add(tid)
        for a in tables[tid].agreements:
            found.setdefault(a, Source(agreements[a], path))
        queue += [(u, [*path, tables[u].name]) for u in tables[tid].tables]
    return list(found.values())


def cell_limit(a: Agreement) -> int:
    return a.terms.smallest_cell or (DEFAULT_CELL if a.person_level else 1)


def findings(w: Work, p: Portfolio) -> list[Finding]:
    data = sources(w, p)
    linked = sum(s.agreement.person_level for s in data) > 1
    replies = {(r.agreement, r.rule): r.answer for r in p.replies if r.work == w.id}
    return [f for s in data for f in _check(w, s, linked, replies, p)]


def _check(w: Work, s: Source, linked: bool, replies: dict, p: Portfolio) -> list[Finding]:
    out: list[Finding] = []
    quarter_end = p.start + timedelta(weeks=WEEKS)
    a, t = s.agreement, s.agreement.terms

    def add(rule: Rule, level: str, text: str, ask: str = "", term: str = "", holds: str = "build"):
        reply = replies.get((a.id, rule))
        refused = level == "wait" and reply == "refused"
        if level == "wait" and reply == "granted":
            return
        if refused:
            level, text = "stop", f"{a.owner} refused the request to {ask}"
        out.append(Finding(rule, a.id, a.name, a.owner, level, text, ask, s.path,
                           a.quotes.get(term or rule, ""), wait_weeks(a) if level == "wait" else 0, holds, refused))

    def clause(rule: Rule, answer: str, doing: str):
        if answer == "no":
            add(rule, "stop", f"The agreement forbids {doing}")
        elif answer == "ask":
            add(rule, "wait", f"The agreement asks for written approval before {doing}", f"allow {doing}")
        elif answer == "silent":
            add(rule, "wait", f"The agreement does not mention {doing}, so the data owner has to say",
                f"allow {doing}")

    purpose = PURPOSE_NAMES[w.purpose]
    if t.purposes is None:
        add("purpose", "wait", "The agreement text names no permitted purpose, so the data owner has to say",
            f"use the data for {purpose}", "purposes")
    elif w.purpose not in t.purposes:
        allowed = ", ".join(PURPOSE_NAMES[x] for x in t.purposes) or "nothing"
        add("purpose", "stop", f"This work is {purpose}. The data may be used only for {allowed}", term="purposes")
    if w.method == "train":
        clause("train", t.train, "training a model on the data")
    if w.host != "own":
        clause("outside", t.outside, "sending the data to an outside vendor's model")
    if w.host == "vendor_abroad":
        clause("abroad", t.abroad, "processing the data outside the United States")
    if a.person_level and linked:
        clause("link", t.link, "linking the data with another person-level source")
    if t.human_review and not w.human_review:
        add("review", "stop", "The agreement wants a person to decide, and this work has no reviewer",
            term="human_review")
    if w.smallest_cell is not None and w.smallest_cell < cell_limit(a):
        basis = "allows none under" if t.smallest_cell else "gives no limit, so the usual one applies: none under"
        add("cell", "stop", f"The output shows counts as small as {w.smallest_cell}. The agreement {basis} "
            f"{cell_limit(a)}", term="smallest_cell")
    if t.ends and t.ends < p.start:
        add("ends", "stop", f"The agreement ended on {t.ends:%b %-d, %Y}")
    elif t.ends and t.ends < quarter_end:
        add("ends", "wait", f"The agreement ends on {t.ends:%b %-d, %Y}, inside this quarter",
            f"renew the agreement before {t.ends:%b %-d, %Y}", holds="live")
    return out
