"""One visitor's copy of the made-up firm: records, waiting changes, log and the shared definition."""

import json
import threading
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .ledger import Change, Ledger

DATA = Path(__file__).parent / "data"
SEED = json.loads((DATA / "companies.json").read_text())
DEFINITION = json.loads((DATA / "customer.json").read_text())
MONTHS = [3, 6, 12, 18, 24]
FIELDS = {"industry": "Industry", "owner": "Owner team", "status": "Status", "mailing": "On the spring mailing"}
VALUES = {
    "industry": ["Logistics", "Packaging", "Food", "Manufacturing", "Printing", "Software", "Other"],
    "owner": SEED["teams"],
    "status": ["active", "inactive"],
    "mailing": ["yes", "no"],
}
AGENTS = {"cleanup": "Cleanup agent", "campaign": "Campaign agent"}
REASONS = {
    "source": "The source is not good enough.",
    "wrong": "The change is wrong.",
    "later": "Not now.",
}
MAX_WAITING = 40


class Refused(Exception):
    """The request is understood and not carried out. The text is shown to the visitor."""


@dataclass
class Proposal:
    id: str
    agent: str
    company: str
    field: str
    before: str
    after: str
    why: str
    source: str
    rests_on: list
    status: str = "waiting"  # waiting, yes, no, undone
    reason: str = ""

    def title(self) -> str:
        return f"{self.company}, {FIELDS[self.field].lower()}: {self.before} → {self.after}"


def nice_day(text: str) -> str:
    day = date.fromisoformat(text[:10])
    return f"{day.day} {day:%B %Y}"


def nice_moment(text: str) -> str:
    return f"{nice_day(text)}, {text[11:]}"


def months_back(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, min(day.day, 28))


class Visitor:
    def __init__(self):
        self.lock = threading.RLock()
        companies = SEED["companies"]
        self.ledger = Ledger({n: {f: c[f] for f in FIELDS} for n, c in companies.items()})
        self.paid = {n: c["last_paid"] for n, c in companies.items()}
        self.definition = dict(DEFINITION)
        self.imported = False
        self.proposals: list[Proposal] = []
        self.log: list[dict] = []
        self.version = 0
        self.last = None  # the proposal last decided or undone

    @property
    def records(self) -> dict:
        return self.ledger.records

    def snapshot(self) -> dict:
        with self.lock:
            return {n: dict(v) for n, v in self.records.items()}

    # the shared definition

    def months(self) -> int:
        return self.definition["paid_within_months"]

    def meaning(self) -> str:
        return f"A customer is a company that paid in the last {self.months()} months."

    def is_customer(self, company: str) -> bool:
        paid = self.paid[company]
        today = date.fromisoformat(SEED["today"])
        return bool(paid) and date.fromisoformat(paid) >= months_back(today, self.months())

    def customer_count(self) -> int:
        with self.lock:
            return sum(self.is_customer(name) for name in self.records)

    def missed_nights(self) -> int:
        if self.imported:
            return 0
        last = datetime.fromisoformat(SEED["payments_last_ran"])
        return (date.fromisoformat(SEED["today"]) - last.date()).days

    # proposals: the only thing an agent can add

    def propose(self, agent, company, field, before, after, why, source, rests_on) -> Proposal:
        with self.lock:
            for p in self.proposals:
                if (p.agent, p.company, p.field, p.before, p.after) == (agent, company, field, before, after):
                    return p
            if sum(p.status == "waiting" for p in self.proposals) >= MAX_WAITING:
                raise Refused("Too many changes are waiting.")
            p = Proposal(f"p{len(self.proposals) + 1}", agent, company, field, before, after, why, source, rests_on)
            self.proposals.append(p)
            self.version += 1
            return p

    def find(self, proposal_id: str) -> Proposal:
        for p in self.proposals:
            if p.id == proposal_id:
                return p
        raise Refused("That change does not exist any more. Reload the page.")

    def _fact(self, fact: dict) -> tuple[bool, str]:
        company = fact["company"]
        if fact["kind"] == "customer":
            wanted = "a customer" if fact["is"] else "not a customer"
            return self.is_customer(company) == fact["is"], f"{company} has to be {wanted}"
        label = FIELDS[fact["field"]].lower()
        holds = self.records[company][fact["field"]] == fact["value"]
        return holds, f"{company}: {label} has to read {fact['value']}"

    def uses_payments(self, p: Proposal) -> bool:
        return p.source == "payments" or any(f["kind"] == "customer" for f in p.rests_on)

    def blockers(self, p: Proposal) -> list[tuple[str, str]]:
        """Why a waiting change cannot be approved now, the worst first."""
        with self.lock:
            found = []
            for fact in p.rests_on:
                holds, text = self._fact(fact)
                if not holds and fact["kind"] == "customer":
                    found.append(("no_longer_holds", f"No longer holds: {text}, by the shared meaning."))
                elif not holds:
                    found.append(("waits_fact", f"Waits: {text} first."))
            now = self.records[p.company][p.field]
            if now != p.before:
                label = FIELDS[p.field].lower()
                found.append(("record_changed", f"Waits: {label} reads {now}, the agent saw {p.before}."))
            if not self.imported and self.uses_payments(p):
                since = nice_moment(SEED["payments_last_ran"])
                found.append(("waits_import", f"Waits: needs payments, and none have come in since {since}."))
            order = ["no_longer_holds", "waits_import", "waits_fact", "record_changed"]
            return sorted(found, key=lambda item: order.index(item[0]))

    def broken_reasons(self, p: Proposal) -> list[str]:
        """For a change already made: facts it rested on that are no longer true."""
        with self.lock:
            return [text for holds, text in map(self._fact, p.rests_on) if not holds]

    # decisions

    def _line(self, kind: str, text: str, proposal: str = "") -> None:
        self.log.append({"step": len(self.log) + 1, "kind": kind, "text": text, "proposal": proposal})
        self.version += 1

    def _still_waiting(self, proposal_id: str) -> Proposal:
        p = self.find(proposal_id)
        if p.status != "waiting":
            done = {"yes": "approved", "no": "refused", "undone": "approved and then undone"}[p.status]
            raise Refused(f"This change was already {done}. It is carried out at most once.")
        return p

    def approve(self, proposal_id: str) -> None:
        with self.lock:
            p = self._still_waiting(proposal_id)
            blockers = self.blockers(p)
            if blockers:
                raise Refused(blockers[0][1])
            rests = tuple((f["company"], f["field"], f["value"]) for f in p.rests_on if f["kind"] == "field")
            self.ledger.apply(Change(p.id, p.company, p.field, p.after, rests))
            p.status, self.last = "yes", p.id
            self._line("yes", f"Yes. {p.title()}", p.id)

    def refuse(self, proposal_id: str, reason: str) -> None:
        with self.lock:
            if reason not in REASONS:
                raise Refused("Pick one of the listed reasons.")
            p = self._still_waiting(proposal_id)
            p.status, p.reason, self.last = "no", REASONS[reason], p.id
            self._line("no", f"No. {p.title()}. Reason: {p.reason}", p.id)

    def decisions(self, agent: str) -> list[dict]:
        with self.lock:
            words = {"yes": "yes", "no": "no", "undone": "undone"}
            decided = [line["proposal"] for line in self.log if line["proposal"]]
            order = dict.fromkeys(reversed(decided))
            mine = [self.find(i) for i in reversed(order) if self.find(i).agent == agent]
            return [{"change": p.title(), "decision": words[p.status], "reason": p.reason} for p in mine]

    # undo

    def _describe(self, ids: list) -> list[dict]:
        return [{"company": p.company, "text": self._because(p)} for p in map(self.find, ids)]

    @staticmethod
    def _because(p: Proposal) -> str:
        if p.field == "mailing" and p.after == "yes":
            return f"{p.company} is on the spring mailing because of it."
        return p.title()

    def _applied(self, proposal_id: str) -> Proposal:
        p = self.find(proposal_id)
        if p.status != "yes":
            raise Refused("This change is not in force, so there is nothing to undo.")
        return p

    def undo_preview(self, proposal_id: str) -> dict:
        with self.lock:
            p = self._applied(proposal_id)
            later = self.ledger.later_same_field(p.id)
            built_on = self.ledger.dependents({p.id})
            everything = {p.id, *later, *built_on}
            everything |= set(self.ledger.dependents(everything))
            also = [c.id for c in self.ledger.standing if c.id in everything and c.id != p.id]
            before = self.ledger.before[p.id]
            now = self.records[p.company][p.field]
            return {
                "version": self.version,
                "id": p.id,
                "company": p.company,
                "field": FIELDS[p.field],
                "now": now,
                "then": now if later else before,
                "stays": now if later else None,
                "older": before,
                "later": [{"company": x.company, "text": x.title()} for x in map(self.find, later)],
                "built_on": self._describe(built_on),
                "also": also,
                "also_text": self._describe(also),
            }

    def undo(self, proposal_id: str, also: list, version: int) -> None:
        with self.lock:
            preview = self.undo_preview(proposal_id)
            if version != preview["version"]:
                raise Refused("Something changed since you looked. Press Undo again to see it as it is now.")
            if not set(also) <= set(preview["also"]):
                raise Refused("Those changes do not rest on this one.")
            ids = [proposal_id, *also]
            self.ledger.undo(set(ids))
            for one in ids:
                p = self.find(one)
                p.status = "undone"
                self._line("undo", f"Undone. {p.title()}", p.id)
            self.last = proposal_id

    # the definition and the nightly job

    def set_months(self, months: int) -> None:
        with self.lock:
            if months not in MONTHS:
                raise Refused("Pick one of the listed periods.")
            if months != self.months():
                self.definition["paid_within_months"] = months
                self.last = None
                self._line("definition", f"Meaning changed. {self.meaning()}")

    def run_import(self) -> None:
        with self.lock:
            if self.imported:
                raise Refused("The payments are already in.")
            self.imported, self.last = True, None
            self.paid.update(SEED["import_brings"])
            new = ", ".join(f"{n} paid on {nice_day(d)}" for n, d in SEED["import_brings"].items())
            self._line("import", f"Payments imported. New: {new}.")
