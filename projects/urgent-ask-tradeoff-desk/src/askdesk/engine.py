"""Books every hour of a plan on a named person and a day, and says why a date slips.

Work is booked in priority order. A task takes the free hours of one qualified person, then a different
qualified person approves it, then the item ships on the next open release day.
"""
from collections import defaultdict
from datetime import date, timedelta

from .model import Plan, Scenario

HORIZON_WEEKS = 12
PARTNER, COACHING = "*partner", "*coaching"
PARTNER_HOURS = 6


def workdays(plan: Plan) -> list[date]:
    off = set(plan.holidays)
    days = (plan.start + timedelta(d) for d in range(HORIZON_WEEKS * 7))
    return [d for d in days if d.weekday() < 5 and d not in off]


def day_text(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def listed(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


class Schedule:
    def __init__(self, plan: Plan, scenario: Scenario, explain: bool = False):
        self.plan, self.sc, self.explain = plan, scenario, explain
        self.days = workdays(plan)
        self.monday = [d - timedelta(d.weekday()) for d in self.days]
        self.people = {p.id: p for p in plan.people}
        self.items = {i.id: i for i in plan.items}
        self.tasks = {t.id: (i, t) for i in plan.items for t in i.tasks}
        self.capacity = {p.id: self._capacity(p) for p in plan.people}
        self.free = {k: list(v) for k, v in self.capacity.items()}
        self.booked: dict[str, dict[int, dict[str, int]]] = {p: defaultdict(lambda: defaultdict(int)) for p in self.free}
        self.qualified_from = {(p.id, d): 0 for p in plan.people for d, s in p.skills.items() if s == "qualified"}
        self.breadth = {p.id: sum(s == "qualified" for s in p.skills.values()) for p in plan.people}
        self.coaching = 0
        self.cost = 0
        self.placed: dict[str, dict] = {}

    def _capacity(self, p) -> list[int]:
        out, oncall = set(p.out), set(p.oncall)
        return [0 if m in out or (p.id, n) in self.sc.absent
                else min(p.focus, self.plan.oncall_focus) if m in oncall else p.focus
                for n, m in enumerate(self.monday)]

    # Booking

    def _finish(self, person: str, hours: int, start: int) -> int | None:
        free = self.free[person]
        for day in range(start, len(free)):
            hours -= free[day]
            if hours <= 0:
                return day
        return None

    def _book(self, person: str, hours: int, start: int, label: str) -> None:
        free = self.free[person]
        day = start
        while hours:
            take = min(free[day], hours)
            if take:
                free[day] -= take
                hours -= take
                self.booked[person][day][label] += take
            day += 1

    def _coach(self, discipline: str, mentor: str, learner: str) -> None:
        left, day, last = self.plan.coaching_hours, self.qualified_from.get((mentor, discipline)), None
        if day is None:
            return
        together = []
        while left and day < len(self.days):
            take = min(self.free[mentor][day], self.free[learner][day], left)
            if take:
                together.append((day, take))
                left -= take
                last = day
            day += 1
        if left:
            return
        for d, take in together:
            for who in (mentor, learner):
                self.free[who][d] -= take
                self.booked[who][d][COACHING] += take
        self.coaching += 2 * self.plan.coaching_hours
        known = self.qualified_from.get((learner, discipline))
        self.qualified_from[(learner, discipline)] = last + 1 if known is None else min(known, last + 1)

    def _qualified(self, discipline: str) -> list[tuple[str, int]]:
        return [(p, d) for (p, skill), d in self.qualified_from.items() if skill == discipline]

    def _place(self, task_id: str) -> dict:
        if task_id in self.placed:
            return self.placed[task_id]
        item, task = self.tasks[task_id]
        out = {"id": task.id, "title": task.title, "discipline": task.discipline, "hours": task.hours,
               "approval_hours": -(-task.hours * self.plan.approval_percent // 100), "author": None, "approver": None,
               "ready": 0, "start": None, "finish": None, "approved": None, "waits_for": None, "blocked": None,
               "no_room": False, "held": ("", "")}
        for dep in task.after:
            needs = [dep] if dep in self.tasks else [t.id for t in self.items[dep].tasks]
            for need in needs:
                owner = self.tasks[need][0]
                if owner.id in self.sc.paused or owner.id not in self.sc.order:
                    out["blocked"] = f"{task.title} waits for {owner.title}, which is paused."
                    break
                before = self._place(need)
                if before["approved"] is None:
                    out["blocked"], out["no_room"] = before["blocked"], before["no_room"]
                    out["waits_for"] = need
                    break
                if before["approved"] + 1 > out["ready"]:
                    out["ready"], out["waits_for"] = before["approved"] + 1, need
        if not out["blocked"]:
            self._assign(item, task, out)
        self.placed[task_id] = out
        return out

    def _assign(self, item, task, out) -> None:
        qualified = self._qualified(task.discipline)
        by_partner = (item.id, task.discipline) in self.sc.partners
        if by_partner:
            start = max(out["ready"], self.plan.partner_onboarding_days)
            finish = start + -(-task.hours // PARTNER_HOURS) - 1
            authors = [(PARTNER, start, finish if finish < len(self.days) else None)]
        else:
            authors = [(p, max(d, out["ready"]), None) for p, d in qualified if task.assignee in (None, p)]
            authors = [(p, s, self._finish(p, task.hours, s)) for p, s, _ in authors]
        best = None
        for who, start, finish in authors:
            if finish is None:
                continue
            for other, since in qualified:
                if other == who:
                    continue
                approved = self._finish(other, out["approval_hours"], max(since, finish + 1))
                if approved is None:
                    continue
                # Same dates: spare the people who cover the most disciplines.
                key = (approved, finish, self.breadth.get(who, 0), who, self.breadth[other], other)
                if best is None or key < best[0]:
                    best = (key, who, start, finish, other, max(since, finish + 1), approved)
        if best is None:
            out["blocked"], out["no_room"] = self._why_nobody(task, qualified, by_partner, authors)
            return
        _, who, start, finish, other, review_start, approved = best
        if self.explain:
            # Read now: work that ranks lower is booked later, into hours this task did not need.
            out["held"] = (self._held_up(who, out["ready"], finish, item.id),
                           self._held_up(other, finish + 1, approved, item.id))
        if who == PARTNER:
            self.cost += task.hours * self.plan.partner_rate
        else:
            self._book(who, task.hours, start, item.id)
        self._book(other, out["approval_hours"], review_start, item.id)
        out.update(author=who, approver=other, start=start, finish=finish, approved=approved)

    def _why_nobody(self, task, qualified, by_partner, authors) -> tuple[str, bool]:
        """The reason, and whether it is only a lack of hours inside the plan."""
        d = task.discipline
        names = [self.people[p].name for p, _ in qualified]
        if not names:
            tail = " A partner may not approve work." if by_partner else ""
            return f"Nobody on the team is qualified in {d}, so {task.title} cannot be approved.{tail}", False
        if len(names) == 1 and not by_partner:
            return f"{names[0]} is the only person qualified in {d}, and nobody may approve their own work.", False
        if task.assignee and not authors:
            return f"{self.people[task.assignee].name} is assigned {task.title} but is not qualified in {d}.", False
        return f"{listed(names)} have no room for {task.title} inside {HORIZON_WEEKS} weeks.", True

    # Result

    def _frozen(self, day: date):
        return next((f for f in self.plan.freezes if f.start <= day <= f.end), None)

    def _late_days(self, due: date, ship: int | None) -> int:
        last = len(self.days) if ship is None else ship
        # The plan starts on a Monday, so days left over from whole weeks begin with a weekend.
        weeks, rest = divmod(max(0, (self.plan.start - due).days - 1), 7)
        before = weeks * 5 + max(0, rest - 2)
        return before + sum(d > due for d in self.days[:last + 1]) + (ship is None and self.days[-1] >= due)

    def _name(self, pid: str) -> str:
        return "The partner" if pid == PARTNER else self.people[pid].name

    def _held_up(self, pid: str, since: int, until: int, own: str) -> str:
        if pid == PARTNER:
            return ""
        other: dict[str, int] = defaultdict(int)
        for day in range(since, until + 1):
            for label, hours in self.booked[pid][day].items():
                other[label] += hours
        names = {COACHING: "coaching", own: "other work in the same commitment"}
        parts = [f"{h} h on {names.get(k) or self.items[k].title}"
                 for k, h in sorted(other.items(), key=lambda kv: -kv[1])]
        away = sum(c == 0 for c in self.capacity[pid][since:until + 1])
        full = self.people[pid].focus
        thin = sum(0 < c < full for c in self.capacity[pid][since:until + 1])
        if away:
            parts.append(f"{plural(away, 'day')} away")
        if thin:
            parts.append(f"{plural(thin, 'day')} on call")
        return listed(parts) if parts else ""

    def _why(self, item, tasks: list[dict], ship: str | None) -> list[str]:
        blocked = [t["blocked"] for t in tasks if t["blocked"]]
        if blocked:
            return list(dict.fromkeys(blocked))
        chain, step = [], max(tasks, key=lambda t: t["approved"])
        while step:
            chain.append(step)
            step = self.placed[step["waits_for"]] if step["waits_for"] else None
        lines = []
        for t in reversed(chain):
            who, other = self._name(t["author"]), self._name(t["approver"])
            line = (f"{t['title']} ({t['discipline']}, {t['hours']} h): {who} has it done by "
                    f"{day_text(self.days[t['finish']])}")
            held, held_approval = t["held"]
            if t["author"] == PARTNER and t["start"] > t["ready"]:
                held = f"{plural(t['start'] - t['ready'], 'day')} of onboarding"
            line += f", after {held}." if held else "."
            line += f" {other} approves by {day_text(self.days[t['approved']])}"
            lines.append(line + (f", after {held_approval}." if held_approval else "."))
        first = max(t["approved"] for t in tasks) + 1
        if first < len(self.days) and (f := self._frozen(self.days[first])):
            lines.append(f"Ready {day_text(self.days[first])}, but releases are frozen for {f.reason}.")
        if ship is None:
            lines.append(f"No open release day is left inside {HORIZON_WEEKS} weeks.")
        return lines

    def item_row(self, item_id: str) -> dict:
        """The outcome of one item without its explanation. The search runs this hundreds of times."""
        item = self.items[item_id]
        base = {"id": item.id, "title": item.title, "due": item.due.isoformat(), "fixed": item.fixed,
                "state": item.state}
        if item.id in self.sc.paused:
            return base | {"ship": None, "status": "paused", "late_days": 0}
        tasks = [self.placed[t.id] for t in item.tasks]
        ship = None
        if all(t["approved"] is not None for t in tasks):
            first = max(t["approved"] for t in tasks) + 1
            ship = next((d for d in range(first, len(self.days)) if not self._frozen(self.days[d])), None)
        late = self._late_days(item.due, ship)
        blocked = any(t["blocked"] for t in tasks)
        impossible = any(t["blocked"] and not t["no_room"] for t in tasks)
        beyond = ship is None and item.due > self.days[-1] and not impossible
        late = max(late, int(impossible))
        status = "beyond" if beyond else "blocked" if blocked else "late" if late else "held"
        return base | {"ship": self.days[ship].isoformat() if ship is not None else None, "status": status,
                       "late_days": 0 if beyond else late}

    def _item(self, item) -> dict:
        row = self.item_row(item.id)
        if row["status"] == "paused":
            return row | {"tasks": [], "why": ["Paused."]}
        tasks = [self.placed[t.id] for t in item.tasks]
        dates = ("start", "finish", "approved")
        shown = [{k: v for k, v in t.items() if k not in ("ready", "held", "no_room")}
                 | {k: self.days[t[k]].isoformat() if t[k] is not None else None for k in dates} for t in tasks]
        return row | {"tasks": shown, "why": self._why(item, tasks, row["ship"])}

    def _load(self) -> dict:
        weeks = sorted(set(self.monday))
        out = {}
        for p in self.people:
            rows = {m: {"week": m.isoformat(), "used": 0, "capacity": 0, "parts": defaultdict(int)} for m in weeks}
            for n, m in enumerate(self.monday):
                rows[m]["capacity"] += self.capacity[p][n]
                for label, h in self.booked[p][n].items():
                    rows[m]["used"] += h
                    rows[m]["parts"][label] += h
            out[p] = list(rows.values())
        return out

    def build(self) -> None:
        for discipline, mentor, learner in self.sc.pairings:
            self._coach(discipline, mentor, learner)
        for item_id in self.sc.order:
            if item_id not in self.sc.paused:
                for t in self.items[item_id].tasks:
                    self._place(t.id)

    def result(self) -> dict:
        items = [self._item(self.items[i]) for i in self.sc.order]
        return {"items": items, "summary": self.summary(items), "load": self._load()}

    def summary(self, items: list[dict]) -> dict:
        missed = [i for i in items if i["status"] in ("late", "blocked")]
        return {"fixed_missed": sum(i["fixed"] for i in missed),
                "broken": sum(not i["fixed"] for i in missed),
                "days_late": sum(i["late_days"] for i in missed),
                "paused": sum(i["status"] == "paused" for i in items),
                "cost": self.cost, "coaching_hours": self.coaching}


def schedule(plan: Plan, scenario: Scenario, explain: bool = False) -> Schedule:
    s = Schedule(plan, scenario, explain)
    s.build()
    return s


def run(plan: Plan, scenario: Scenario) -> dict:
    return schedule(plan, scenario, explain=True).result()
