"""The state of the week, worked out again from the tables and the log each time. The server keeps nothing."""
from collections import Counter
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from . import inputs
from .chance import expected, largest_wave, outcome
from .inputs import InputError
from .reading import Reading

WANTS = {"booked", "offered", "moved", "line"}
ALARM = "Someone from the office will call you right away. If you are in danger, leave the house and call 911."
DUE = {"offered", "moved"}


class Rules(BaseModel):
    limit_percent: int = Field(10, ge=1, le=50)
    keep: dict[str, Annotated[int, Field(ge=0, le=200)]] = Field({"heating": 1, "plumbing": 1}, max_length=20)
    order: list[str] = Field(["estimate", "maintenance", "lapsed"], max_length=20)
    gap_days: int = Field(30, ge=0, le=365)


class Step(BaseModel):
    kind: Literal["wave", "reply", "close", "out", "back", "offer", "handled"]
    ids: list[str] = Field([], max_length=3000)
    id: str = Field("", max_length=80)
    text: str = Field("", max_length=600)
    result: Literal["", "booked", "offered", "line", "person", "stopped", "no"] = ""
    visit: str = Field("", max_length=80)
    urgent: bool = False
    source: str = Field("", max_length=10)
    note: str = Field("", max_length=300)
    say: str = Field("", max_length=400)
    offer: list[Annotated[str, Field(max_length=40)]] = Field([], max_length=3)


class State(BaseModel):
    customers: str = Field(max_length=400_000)
    visits: str = Field(max_length=30_000)
    history: str = Field(max_length=10_000)
    rules: Rules = Rules()
    log: list[Step] = Field([], max_length=6000)


def _ask(times: list[str]) -> str:
    return f"We have {' or '.join(times)}. {'Which one works?' if len(times) > 1 else 'Does that work?'}"


def window(v: dict) -> str:
    start, end = v["window"]
    return f"{v['day']} {start - 12 if start > 12 else start}-{end - 12 if end > 12 else end}"


class Board:
    def __init__(self, state: State):
        self.rules = state.rules
        self.customers = {c["id"]: c for c in inputs.table("customers", state.customers)}
        rows = inputs.table("visits", state.visits)
        rows.sort(key=lambda v: (inputs.DAYS.index(v["day"]), v["window"]))
        self.visits = {v["visit"]: {**v, "by": "", "out": False} for v in rows}
        self.history = {(h["trade"], h["reason"]): (h["texts"], h["yes"]) for h in inputs.table("history", state.history)}
        self.people: dict[str, dict] = {}
        self.waves = 0
        self.pending = False
        for n, step in enumerate(state.log, 1):
            try:
                self.apply(step)
            except KeyError:
                raise InputError(f"Step {n} of the log does not fit the tables. Reset the week and start again.") from None

    def trades(self) -> list[str]:
        return list(dict.fromkeys(v["trade"] for v in self.visits.values()))

    def apply(self, s: Step) -> None:
        if s.kind == "wave":
            if self.pending:
                raise InputError("The last texts have no answers yet. Let the replies come in first.")
            self.waves += 1
            for i in s.ids:
                c = self.customers[i]
                if i in self.people or c["opted_out"] or c["open_complaint"] or c["next_visit"]:
                    raise InputError(f"{c['name']} may not get a text in this wave.")
                self.people[i] = {"status": "texted", "wave": self.waves, "visit": "", "talk": [], "offer": [], "closed": False, "urgent": False}
            self.pending = True
        elif s.kind == "close":
            self.pending = False
            for p in self.people.values():
                p["closed"] = True
        elif s.kind == "out":
            v = self.visits[s.visit]
            v["out"] = True
            if v["by"]:
                p = self.people[v["by"]]
                held = p["status"] == "person" or self._stopped(p)  # no text from the agent, the office calls
                p |= {"status": "person" if held else "moved", "visit": "", "offer": []}
                gone = f"{v['technician'] or 'the technician'} is out on {window(v)}"
                p["talk"].append({"text": "", "say": "" if held else f"We are sorry, {gone}. We are looking for another time.",
                                  "source": "", "result": "",
                                  "note": f"The booked visit is gone, {gone}. The agent may not text here, so the office must call." if held else ""})
                v["by"] = ""
        elif s.kind == "back":
            self.visits[s.visit]["out"] = False
        elif s.kind == "handled":
            p = self.people[s.id]
            p |= {"status": "booked" if p["visit"] else "stopped" if self._stopped(p) else "handled", "urgent": False}
        elif s.kind == "offer":
            p = self.people[s.id]
            p |= {"status": "offered", "offer": s.offer}
            p["talk"].append({"text": "", "say": s.say, "source": "", "note": "", "result": ""})
        else:
            p = self.people[s.id]
            if s.result == "booked":
                self._book(s, p)
            elif p["visit"] and s.result == "no":
                self.visits[p["visit"]]["by"] = ""
                p["visit"] = ""
            if not (p["visit"] and s.result == "offered"):
                p["status"] = s.result
            p["urgent"], p["offer"] = s.urgent, s.offer
            p["talk"].append({"text": s.text, "say": s.say, "source": s.source, "note": s.note, "result": s.result, "urgent": s.urgent})

    @staticmethod
    def _stopped(p: dict) -> bool:
        return any(t["result"] == "stopped" for t in p["talk"])

    def _book(self, s: Step, p: dict) -> None:
        v = self.visits[s.visit]
        if v["out"] or v["by"] not in ("", s.id) or v["trade"] != self.customers[s.id]["trade"]:
            raise InputError(f"The visit {window(v)} is not open for {self.customers[s.id]['name']}.")
        if p["visit"]:
            self.visits[p["visit"]]["by"] = ""
        v["by"], p["visit"] = s.id, s.visit

    # Which visits are free

    def open(self, trade: str) -> list[dict]:
        return [v for v in self.visits.values() if v["trade"] == trade and not v["by"] and not v["out"]]

    def _count(self, trade: str, among: set[str], but: str = "") -> int:
        return sum(p["status"] in among and self.customers[i]["trade"] == trade and i != but for i, p in self.people.items())

    def free_for(self, i: str) -> int:
        """Visits this homeowner may be given: open, less those kept for emergencies and those already offered to others."""
        trade = self.customers[i]["trade"]
        return len(self.open(trade)) - self.rules.keep.get(trade, 0) - self._count(trade, DUE, i)

    def offer_for(self, i: str) -> Step | None:
        """New times for a homeowner who is owed one and holds no offer that is still open."""
        times = list(dict.fromkeys(window(v) for v in self.open(self.customers[i]["trade"])))[:3]
        if any(t in times for t in self.people[i]["offer"]):
            return None
        return Step(kind="offer", id=i, offer=times, say=_ask(times))

    def to_ask(self) -> list[str]:
        """Homeowners the agent owes a time, and those first in line once a visit is free."""
        return [i for i, p in self.people.items() if p["status"] in DUE | {"line"} and self.free_for(i) > 0]

    def to_fill(self, trade: str) -> int:
        return len(self.open(trade)) - self.rules.keep.get(trade, 0) - self._count(trade, DUE | {"line"})

    # Who may be texted

    def known(self, trade: str) -> dict:
        """Past answers, with the answers of this week added. Silence counts as no."""
        out = {r: n for (t, r), n in self.history.items() if t == trade}
        for i, p in self.people.items():
            c = self.customers[i]
            if p["closed"] and c["trade"] == trade:
                texts, yes = out.get(c["reason"], (0, 0))
                out[c["reason"]] = (texts + 1, yes + any(t["result"] in WANTS for t in p["talk"]))
        return out

    def barred(self, c: dict) -> str:
        if c["opted_out"]:
            return "Asked for no texts"
        if c["open_complaint"]:
            return "Has an open complaint, so a person calls first"
        if c["next_visit"]:
            return f"Already booked for {c['next_visit']}"
        if c["last_texted_days"] is not None and c["last_texted_days"] < self.rules.gap_days:
            return f"Texted {c['last_texted_days']} days ago, the gap is {self.rules.gap_days}"
        return "" if c["trade"] in self.trades() else f"No visits for {c['trade']} this week"

    def ranked(self, trade: str) -> list[dict]:
        order = {r: n for n, r in enumerate(self.rules.order)}
        may = [c for c in self.customers.values() if c["trade"] == trade and c["id"] not in self.people and not self.barred(c)]
        return sorted(may, key=lambda c: (order.get(c["reason"], len(order)), c["reason"], -c["value_usd"], -c["days_waiting"], c["id"]))

    def wave(self, trade: str) -> tuple[list[dict], int]:
        ranked = self.ranked(trade)
        if self.pending:
            return ranked, 0
        return ranked, largest_wave([c["reason"] for c in ranked], self.known(trade), self.to_fill(trade), self.rules.limit_percent / 100)

    def view(self) -> dict:
        trades, people = [], []
        for t in self.trades():
            ranked, n = self.wave(t)
            known, fill = self.known(t), max(0, self.to_fill(t))
            reasons = [c["reason"] for c in ranked]

            def at(k, reasons=reasons, known=known, fill=fill):
                return outcome(Counter(reasons[:k]), known, fill)

            steps = sorted({round(len(ranked) * k / 40) for k in range(41)} | {n})
            trades.append({
                "trade": t, "due": len(ranked), "wave": n, "fill": fill, "short": -min(0, self.to_fill(t)), "line": self._count(t, {"line"}),
                "keep": self.rules.keep.get(t, 0),
                "now": at(n), "next": at(n + 1)["too_many"] if n < len(ranked) else None, "all": at(len(ranked)),
                "curve": [[k, round(at(k)["too_many"], 4)] for k in steps],
                "shares": [{"reason": r, "texts": known.get(r, (0, 0))[0], "yes": known.get(r, (0, 0))[1], "share": expected(*known.get(r, (0, 0)))}
                           for r in sorted(set(reasons) | set(known), key=lambda r: (self.rules.order.index(r) if r in self.rules.order else 99, r))]})
            for place, c in enumerate(ranked, 1):
                people.append(self._row(c, "now" if place <= n else "wait", self._why(ranked, place, n, fill)))
        for c in self.customers.values():
            if c["id"] not in self.people and (why := self.barred(c)):
                people.append(self._row(c, "not", why))
        talks = [{**self._row(self.customers[i], p["status"], ""), "wave": p["wave"], "talk": p["talk"], "urgent": p["urgent"], "closed": p["closed"],
                  "visit": window(self.visits[p["visit"]]) if p["visit"] else ""} for i, p in self.people.items()]
        visits = [{"visit": v["visit"], "day": v["day"], "window": window(v), "trade": v["trade"], "technician": v["technician"], "out": v["out"],
                   "by": self.customers[v["by"]]["name"] if v["by"] else ""} for v in self.visits.values()]
        return {"trades": trades, "people": people, "talks": talks, "visits": visits, "waves": self.waves, "pending": self.pending,
                "can_answer": self.pending or bool(self.to_ask())}

    def _row(self, c: dict, status: str, why: str) -> dict:
        return {k: c[k] for k in ("id", "name", "trade", "reason", "value_usd", "days_waiting")} | {"status": status, "why": why}

    def _place(self, ranked: list[dict], place: int) -> str:
        """What put this homeowner here, told against the one before."""
        c, before = ranked[place - 1], ranked[place - 2] if place > 1 else None
        if not before or before["reason"] != c["reason"]:
            return f"{c['reason']} comes {'next' if before else 'first'} in your order"
        if before["value_usd"] != c["value_usd"]:
            return f"worth less than {before['name']}"
        return f"same worth {'as' if before['days_waiting'] != c['days_waiting'] else 'and wait as'} {before['name']}" + (
            ", shorter wait" if before["days_waiting"] != c["days_waiting"] else "")

    def _why(self, ranked: list[dict], place: int, n: int, fill: int) -> str:
        if self.pending:
            return "Waits until the last texts are answered"
        if place <= n:
            return f"Number {place} of {n}: {self._place(ranked, place)}"
        if fill <= 0:
            return "No visit is left to offer"
        if not n:
            return "One text would already pass your limit"
        return f"Number {place}. The first {f'{n} are' if n > 1 else 'one is'} enough for {fill} open {'visit' if fill == 1 else 'visits'}"

    # What the agent does with a reply

    def answer(self, i: str, text: str, r: Reading) -> Step:
        if i not in self.people:
            raise InputError("This homeowner was not texted, so there is no reply to read.")
        base = {"kind": "reply", "id": i, "text": text, "source": r.source, "note": r.note, "urgent": r.urgent}
        c, p = self.customers[i], self.people[i]
        if (p["status"] == "person" or self._stopped(p)) and r.intent != "stop":
            note = "Asked for no texts before, so a person looks at this." if self._stopped(p) else "The office has this conversation."
            return Step(**base | {"note": note, "urgent": r.urgent or p["urgent"]}, result="person", say="Someone from the office will get back to you.")
        if r.intent == "stop":
            stays = f" Your visit on {window(self.visits[p['visit']])} stays booked. Please call us to change it." if p["visit"] else ""
            call = f"{ALARM} " if r.urgent else ""
            return Step(**base | {"urgent": r.urgent or p["urgent"]}, result="stopped", say=f"{call}You will get no more texts from us.{stays}")
        if r.intent == "no":
            return Step(**base, result="no", say="Thanks for letting us know.")
        if r.intent != "visit":
            say = ALARM if r.urgent else "Someone from the office will get back to you about this."
            return Step(**base, result="person", say=say)
        mine = [self.visits[p["visit"]]] if p["visit"] else []
        room = self.free_for(i) + len(mine)
        free = sorted(self.open(c["trade"]) + mine, key=lambda v: (inputs.DAYS.index(v["day"]), v["window"]))
        if room <= 0 or not free:
            return Step(**base, result="line", say="This week is full. You are on the waiting list, and we text you if a visit opens.")
        fits = [v for v in free if self._fits(v, r)]
        named = r.day or r.hour or r.part or r.pick
        if p["offer"] and (r.pick or r.any_time):  # "the first one" means the first of the times this homeowner was offered
            meant = p["offer"][r.pick - 1:][:1] if r.pick > 0 else p["offer"][-1:] if r.pick else p["offer"]
            fits = [v for v in fits if window(v) in meant]
        elif r.agrees and len(p["offer"]) == 1:  # "yes" to a single time takes it
            fits = [v for v in fits if window(v) in p["offer"]]
            named = True
        elif r.pick:
            fits = []
        if fits and (r.any_time or named and len({(v["day"], v["window"]) for v in fits}) == 1):
            v = fits[0]
            tech = f" with {v['technician']}" if v["technician"] else ""
            return Step(**base, result="booked", visit=v["visit"], say=f"You are booked for {window(v)}{tech}. Reply here if that does not work.")
        options = list(dict.fromkeys(window(v) for v in fits or [v for v in free if v["day"] not in r.not_days] or free))[:3]
        gone = "" if fits or not named else "That time was just taken. " if p["offer"] and (r.pick or r.agrees) else "That time is not open. "
        return Step(**base, result="offered", offer=options, say=gone + _ask(options))

    @staticmethod
    def _fits(v: dict, r: Reading) -> bool:
        start, end = v["window"]
        return (v["day"] not in r.not_days and (not r.day or v["day"] == r.day) and (not r.hour or start <= r.hour < end)
                and (not r.part or (r.part == "morning") == (start < 12)))
