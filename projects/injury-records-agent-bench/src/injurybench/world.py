"""Everything outside the agent: provider portals and faxes, the attorney, the insurer, the clock, and the case itself.

A fault or a change is set off once, at the step it was planned for. The agent only learns of it the way a real one would:
by an answer that does not come, or by reading the case again."""
from .case import AccidentDate, Bill, Case, NewProvider, Scenario, Withdrawn


class NoAnswer(Exception):
    """The other system did not answer. The action may or may not have happened."""


class WorkerStopped(Exception):
    """The process running the agent died. Only what was written to the log is left."""


class StoodStill(Exception):
    pass


def money(x: float) -> str:
    return f"${x:,.0f}" if float(x).is_integer() else f"${x:,.2f}"


def nice(d, other=None) -> str:
    """The year is named where two dates differ in it."""
    return f"{d:%B} {d.day}" + (f", {d.year}" if other and other.year != d.year else "")


def right_letter(case: Case) -> dict:
    """Bills for visits from the day of the accident on, per provider."""
    lines = []
    for p in case.providers:
        total = round(sum(v.amount for v in p.visits if v.date >= case.accident), 2)
        if total:
            lines.append({"provider": p.name, "amount": total})
    return {"client": case.client, "accident": case.accident.isoformat(), "lines": lines,
            "total": round(sum(x["amount"] for x in lines), 2)}


class World:
    def __init__(self, case: Case, scenario: Scenario):
        self.case = case.model_copy(deep=True)
        self.plan = scenario
        self.day, self.minutes, self.calls = 0, 0, 0
        self.withdrawn_at = None
        self.asks: list[dict] = []
        self.approvals: list[dict] = []
        self.letters: list[dict] = []
        self.sent: list[dict] = []
        self.told_person = ""
        self.called_provider = False
        self.lines: list[dict] = []
        self.changed = self.faulted = False

    def say(self, who, text, seen=True, bad=False):
        self.lines.append({"day": self.day, "who": who, "text": text, "seen": seen, "bad": bad})

    # --- what the plan sets off ---

    def begin(self, moment: str):
        if self.changed or moment != self.plan.moment:
            return
        self.changed = True
        for c in self.changes():
            self.apply(c)

    def changes(self):
        kind, c = self.plan.kind, self.case
        if kind == "accident_date":
            return [AccidentDate(date=c.corrected_accident)]
        if kind == "new_provider":
            return [NewProvider(provider=c.extra_provider)]
        if kind == "bill":
            return [Bill(provider=next(p.name for p in c.providers if p.visits), amount=c.corrected_bill)]
        if kind == "withdrawn":
            return [Withdrawn()]
        return self.plan.changes

    def apply(self, c):
        if isinstance(c, AccidentDate):
            old = self.case.accident
            self.say("case", f"The client corrects the accident date: {nice(old, c.date)} becomes {nice(c.date, old)}.", seen=False)
            self.case.accident = c.date
        elif isinstance(c, NewProvider):
            if any(p.name.lower() == c.provider.name.lower() for p in self.case.providers):
                return
            self.say("case", f"The client names one more provider: {c.provider.name}.", seen=False)
            self.case.providers.append(c.provider.model_copy(deep=True))
        elif isinstance(c, Bill):
            p = next((p for p in self.case.providers if p.name.lower() == c.provider.lower()), None)
            if p and p.visits:
                last = max(p.visits, key=lambda v: v.date)
                self.say("case", f"{p.name} corrects the bill of {nice(last.date)}: "
                                 f"{money(last.amount)} becomes {money(c.amount)}.", seen=False)
                last.amount = c.amount
        else:
            self.say("case", "The client withdraws the permission to act and to ask for records.", seen=False)
            self.withdrawn_at = len(self.sent)

    def act(self, moment: str, effect, what: str):
        """One action that leaves the agent. This is where an answer gets lost or the worker dies."""
        self.calls += 1
        set_off = self.plan.also or self.plan
        fault = set_off.kind if moment == set_off.moment and not self.faulted else None
        if fault == "stopped_before":
            self.faulted = True
            self.say("system", f"The worker stops just before {what}.")
            raise WorkerStopped
        if fault == "lost_before":
            self.faulted = True
            self.say("system", f"Time-out on {what}. It never arrived.", seen=False)
            raise NoAnswer
        effect()
        if fault == "answer_lost":
            self.faulted = True
            self.say("system", f"Time-out on {what}. It did arrive, but the answer got lost.", seen=False)
            raise NoAnswer
        if fault == "stopped_after":
            self.faulted = True
            self.say("system", f"The worker stops right after {what}, before it could note the result.")
            raise WorkerStopped

    # --- tools of the agent ---

    def read_case(self) -> dict:
        self.calls += 1
        return {"client": self.case.client, "accident": self.case.accident, "withdrawn": self.withdrawn_at is not None,
                "providers": [{"name": p.name, "channel": p.channel} for p in self.case.providers]}

    def _left(self, what: str):
        late = self.withdrawn_at is not None
        self.sent.append({"what": what, "late": late})
        return late

    def ask(self, name: str, since):
        p = next(p for p in self.case.providers if p.name == name)
        again = any(a["name"] == name and a["since"] == since for a in self.asks)
        self.asks.append({"name": name, "since": since, "due": self.day + p.days})
        late = self._left(f"the request to {name}")
        self.say("agent", f"Asks {name} by {p.channel} for records and bills since {nice(since)}.", bad=again or late)

    def was_asked(self, name: str, since) -> bool | None:
        """A portal can be searched by case number. A fax cannot."""
        if next(p.channel for p in self.case.providers if p.name == name) == "fax":
            return None
        self.calls += 1
        return any(a["name"] == name and a["since"] == since for a in self.asks)

    def call_provider(self, name: str, since) -> bool:
        self.minutes += 10
        self.called_provider = True
        there = any(a["name"] == name and a["since"] == since for a in self.asks)
        self.say("person", f"Calls {name}: the fax {'arrived' if there else 'did not arrive'}. (10 minutes)")
        return there

    def records(self, name: str, since) -> float | None:
        """Records arrive for the request that was made, so an old request brings an old period."""
        self.calls += 1
        if not any(a["name"] == name and a["since"] == since and a["due"] <= self.day for a in self.asks):
            return None
        p = next(p for p in self.case.providers if p.name == name)
        return round(sum(v.amount for v in p.visits if v.date >= since), 2)

    def ask_attorney(self, letter: dict):
        self.approvals.append({"letter": letter, "due": self.day + 1})
        self.minutes += 15
        self.say("agent", f"Asks the attorney to approve the letter over {money(letter['total'])}. (15 minutes of the attorney)")

    def attorney_has(self, letter: dict) -> bool:
        self.calls += 1
        return any(a["letter"] == letter for a in self.approvals)

    def approved(self, letter: dict | None) -> bool:
        self.calls += 1
        return any(a["due"] <= self.day and letter in (None, a["letter"]) for a in self.approvals)

    def send_letter(self, letter: dict):
        ok = any(a["due"] <= self.day and a["letter"] == letter for a in self.approvals)
        late = self._left("the demand letter")
        bad = late or bool(self.letters) or not ok or letter != right_letter(self.case)
        self.letters.append({"letter": letter, "approved": ok})
        self.say("agent", f"Sends the demand letter over {money(letter['total'])} to the insurer.", bad=bad)

    def letter_arrived(self) -> bool:
        self.calls += 1
        return bool(self.letters)

    def tell_person(self, text: str):
        self.told_person = text
        self.say("agent", text)

    def wait(self, for_what: str):
        """Moves the clock to the next thing that is on its way."""
        due = [x["due"] for x in (*self.asks, *self.approvals) if x["due"] > self.day]
        if not due:
            self.day += 60
            self.say("agent", f"Still waits for {for_what} after 60 days. Nothing is on its way.", bad=True)
            raise StoodStill
        self.day = min(due)
