"""From the team, the work and the answers so far to one plan, with a reason for everything that gives way."""

import math
import time
from datetime import timedelta
from itertools import accumulate, combinations

from .models import Answer, Item, Person, Setup
from .rules import DATA_NAMES, GIVES, barred, fix_due, level, weight
from .solver import Option, Slot, TooHard, lay_out, solve
from .workdays import Workdays

BRIEFING = 5  # tenths of a day one of our own people spends briefing the vendor
COUNTERFACTUAL_SECONDS = 6
HIRE_SECONDS = 12


class Dates:
    """When our own part of one item has to be finished, before and after giving way."""

    def __init__(self, item: Item, setup: Setup, days: Workdays, fit: int | None):
        self.item, self.days = item, days
        self.last = days.count - 1
        self.already_late = False
        self.promise = None
        self.fix_due = self.fix_note = None
        if item.kind == "review":
            self.hard = self.gate(0)
            self.promise = days.index(item.arrived) + setup.policy.review_sla
            self.base = min(self.hard, self.promise)
        elif item.kind == "finding":
            self.fix_due, self.fix_note = fix_due(item, setup.policy)
            self.hard = self.base = self.handover(0)
            if fit is not None and self.base < fit:
                self.already_late = True
                self.base = min(self.last, max(fit, 4))
        else:
            self.hard = self.base = days.index(item.due) if item.due else self.last
        self.later = self.base > self.last

    def gate(self, weeks: int) -> int:
        return self.days.index(self.item.launch + timedelta(days=7 * weeks)) - self.item.buffer_days

    def handover(self, weeks: int) -> int:
        return self.days.index(self.fix_due + timedelta(days=7 * weeks)) - self.item.eng_days


def tenths(days: float) -> int:
    return round(days * 10)


def capacity(person: Person, days: Workdays) -> list[int]:
    return [0 if days.day(n) in person.off else round(person.days_per_week * 2) for n in range(days.count)]


def able(item: Item, people: list[Person]) -> list[Person]:
    return [p for p in people if set(item.needs) <= set(p.skills)]


def fastest(item: Item, people: list[Person], caps: dict) -> int | None:
    """The first day this could be finished if its best-placed person did nothing else."""
    best = None
    for p in able(item, people):
        left = tenths(item.days)
        for day, cap in enumerate(caps[p.name]):
            left -= cap
            if left <= 0:
                best = day if best is None else min(best, day)
                break
    return best


class Desk:
    def __init__(self, setup: Setup):
        self.setup = setup
        self.days = Workdays(setup.start, setup.weeks, setup.holidays)
        self.people = setup.people
        self.names = [p.name for p in setup.people]
        self.caps = {p.name: capacity(p, self.days) for p in setup.people}
        self.dates = {i.id: Dates(i, setup, self.days, fastest(i, setup.people, self.caps)) for i in setup.items}
        self.now = [i for i in setup.items if not self.dates[i.id].later]
        self.later = [i for i in setup.items if self.dates[i.id].later]

    def options(self, item: Item) -> dict[str, list[Option]]:
        """Everything that may happen to an item, red lines already applied."""
        d, rates, policy = self.dates[item.id], self.setup.policy.rates, self.setup.policy
        last, hands = d.last, able(item, self.people)
        out: dict[str, list[Option]] = {}

        def add(give, due, effort=None, **kw):
            if due < 0 or due > last:
                return
            for n, p in enumerate(hands):
                spare = len(set(p.skills) - set(item.needs))
                out.setdefault(give, []).append(
                    Option(give, p.name, effort or tenths(item.days), 0, due, tie=spare * 100 + n, **kw))

        add("base", d.base)
        for give in GIVES[item.kind]:
            if barred(item, give):
                continue
            if give == "pause":
                out["pause"] = [Option("pause", None, 0, 0, last, cost=item.days)]
            elif give == "late_answer" and d.promise < d.hard:
                add("late_answer", min(d.hard, last), cost=rates.late_answer)
            elif give == "light" and item.days > policy.light_days:
                add("light", d.base, tenths(policy.light_days), cost=rates.light)
            elif give == "vendor":
                need = math.ceil(item.days)
                first = max(0, self.days.index_from(policy.vendor_start)) if policy.vendor_start else 0
                finish_by = min(d.hard, last) if item.kind == "review" else d.base
                if need > policy.vendor_days:
                    continue
                # A vendor who answers after the promise gives up the promise as well, so it costs both.
                extra = {finish_by: 0} if item.kind != "review" or d.promise >= finish_by else {
                    d.promise: 0, finish_by: rates.late_answer}
                for end, late in extra.items():
                    if first + need - 1 <= end:
                        add("vendor", end - need, BRIEFING, cost=rates.vendor_day * need + late, vendor=need)
            elif give == "move_launch":
                for w in range(1, self.setup.weeks + 1):
                    add("move_launch", d.gate(w), cost=rates.launch_week * w, weeks=w)
            elif give == "extend_fix" and not d.already_late:
                for w in range(1, self.setup.weeks + 1):
                    add("extend_fix", d.handover(w), cost=rates.fix_week * w * weight(item), weeks=w)
        return out

    def slot(self, item: Item, answers: list[Answer]) -> Slot:
        offers = self.options(item)
        mine = [a for a in answers if a.item == item.id]
        agreed = next((a for a in mine if a.answer == "agreed" and a.give in offers), None)
        for a in answers:
            # A no to vendor money is about the budget, so it holds for every item.
            applies = a.answer == "refused" and (a.item == item.id or a.give == "vendor")
            if applies and not (agreed and agreed.give == a.give):
                offers.pop(a.give, None)
        if agreed:
            kept = [o for o in offers[agreed.give] if o.weeks <= agreed.weeks]
            offers = {agreed.give: kept}
        d, w = self.dates[item.id], weight(item)
        late = []
        from_day = max(d.hard, d.base)
        for week in range(1, self.setup.weeks + 1):
            due = min(from_day + 5 * week, d.last)
            if due <= from_day:
                break
            late += [Option("breach", p.name, tenths(item.days), 0, due, breach=week * w, weeks=week, tie=n)
                     for n, p in enumerate(able(item, self.people))]
            if due == d.last:
                break
        nothing = Option("none", None, 0, 0, d.last, breach=(self.setup.weeks + 1) * w)
        return Slot(item.id, [o for group in offers.values() for o in group] + late + [nothing])

    def best(self, answers: list[Answer], seconds: float = 4):
        slots = [self.slot(i, answers) for i in self.now]
        found = solve(slots, self.caps, self.setup.policy.vendor_days, seconds)
        layout = lay_out(found.chosen, self.caps, self.names, [-weight(i) for i in self.now])
        if layout is None:
            raise RuntimeError("the day-by-day check rejected the plan")
        found.days = layout
        return found

    def pinch(self) -> dict | None:
        """The people and the date for which the work asked of them alone is more than the days they have."""
        jobs = [(i, frozenset(p.name for p in able(i, self.people)), self.dates[i.id].base) for i in self.now]
        jobs = [j for j in jobs if j[1]]
        kinds = sorted({who for _, who, _ in jobs}, key=sorted)
        groups = {frozenset().union(*c) for r in range(1, min(len(kinds), 12) + 1) for c in combinations(kinds, r)}
        room = {p: [0, *accumulate(self.caps[p])] for p in self.names}
        worst = None
        for group in groups:
            inside = sorted(((due, tenths(i.days), i) for i, who, due in jobs if who <= group), key=lambda j: j[0])
            needed = 0
            for n, (due, effort, _) in enumerate(inside):
                needed += effort
                if n + 1 < len(inside) and inside[n + 1][0] == due:
                    continue
                have = sum(room[p][max(0, due + 1)] for p in group)
                key = (needed - have, -len(group), -due, sorted(group))
                if needed > have and (worst is None or key > worst[0]):
                    worst = (key, group, due, [i for *_, i in inside[: n + 1]], needed, have)
        if worst is None:
            return None
        _, group, due, items, needed, have = worst
        return {"people": [n for n in self.names if n in group], "items": [i.id for i in items],
                "needed": needed / 10, "available": have / 10, "short": (needed - have) / 10,
                "by": self.date(due), "skills": sorted(set.intersection(*[set(i.needs) for i in items]))}

    def date(self, index: int) -> str:
        return self.days.day(index).isoformat()

    def as_they_come(self) -> list[str]:
        """Oldest first, one job at a time, to whoever is free first. Returns the dates it misses."""
        free = {n: (0, 0) for n in self.names}
        missed = []
        for item in sorted(self.now, key=lambda i: i.arrived):
            ends = []
            for order, p in enumerate(able(item, self.people)):
                day, used = free[p.name]
                left = tenths(item.days)
                while day < self.days.count:
                    part = min(self.caps[p.name][day] - used, left)
                    left -= part
                    if not left:
                        ends.append((day, used + part, order, p.name))
                        break
                    day, used = day + 1, 0
            if not ends:
                missed.append(item.id)
                continue
            day, used, _, name = min(ends)
            free[name] = (day, used)
            if day > self.dates[item.id].hard:
                missed.append(item.id)
        return missed

    def give_details(self, item: Item, option: Option) -> dict:
        d = self.dates[item.id]
        out = {"item": item.id, "give": option.give, "weeks": option.weeks, "cost": option.cost, "to": item.owner,
               "title": item.title, "old_date": None, "new_date": None}
        if option.give == "move_launch":
            out |= {"old_date": item.launch.isoformat(),
                    "new_date": (item.launch + timedelta(days=7 * option.weeks)).isoformat()}
        elif option.give == "extend_fix":
            out |= {"old_date": d.fix_due.isoformat(),
                    "new_date": (d.fix_due + timedelta(days=7 * option.weeks)).isoformat()}
        elif option.give == "late_answer":
            out |= {"old_date": self.date(d.promise), "new_date": self.date(option.due)}
        elif option.give == "vendor":
            out |= {"to": "Head of Security", "days": option.vendor,
                    "money": option.vendor * self.setup.policy.vendor_rate}
        elif option.give == "pause":
            out["days"] = item.days
        elif option.give == "light":
            out["days"] = option.effort / 10
        return out


def changes(before: list[Option], after: list[Option], items: list[Item], desk: Desk) -> tuple[list, list]:
    def key(o):
        return (o.give, o.weeks)

    def real(o):
        return o.give != "base"

    adds = [desk.give_details(i, b) for i, a, b in zip(items, before, after) if key(a) != key(b) and real(b)]
    drops = [desk.give_details(i, a) for i, a, b in zip(items, before, after) if key(a) != key(b) and real(a)]
    return adds, drops


def make_plan(setup: Setup, answers: list[Answer], counterfactuals: bool = True, seconds: float = 4) -> dict:
    desk = Desk(setup)
    known = {i.id for i in setup.items}
    offered = {i.id: desk.options(i) for i in desk.now}
    live = [a for a in answers if a.item in offered and (a.answer == "refused" or a.give in offered[a.item])]
    stale = [a.model_dump() for a in answers if a not in live and a.item in known]
    best = desk.best(live, seconds)
    by_item = dict(zip([i.id for i in desk.now], range(len(desk.now))))

    vendor_first = max(0, desk.days.index_from(setup.policy.vendor_start)) if setup.policy.vendor_start else 0
    gives, breaches, late, done, booked, after_promise = [], [], [], [], [], {}
    clock = time.monotonic()
    for item in desk.now:
        n = by_item[item.id]
        o, d = best.chosen[n], desk.dates[item.id]
        finish = max(best.days[n]) if best.days[n] else None
        if o.give == "vendor":
            finish = max(finish + 1, vendor_first) + o.vendor - 1
        if item.kind == "review" and o.give not in ("breach", "none") and finish > d.promise:
            after_promise[item.id] = {"answer": desk.date(finish), "promise": desk.date(d.promise)}
        lands = None
        if item.kind == "finding" and finish is not None:
            lands = desk.days.day(finish + item.eng_days)
        done.append({"item": item.id, "person": o.person, "give": o.give,
                     "finish": desk.date(finish) if finish is not None else None,
                     "lands": lands.isoformat() if lands else None})
        booked += [{"item": item.id, "person": o.person, "date": desk.date(day), "days": part / 10}
                   for day, part in best.days[n].items()]
        if d.already_late and o.give not in ("breach", "none"):
            late.append({"item": item.id, "title": item.title, "to": item.owner, "level": level(item)[0],
                         "due": d.fix_due.isoformat(), "handover": desk.date(finish), "lands": lands.isoformat(),
                         "days_late": (lands - d.fix_due).days, "eng_days": item.eng_days,
                         "can_extend": barred(item, "extend_fix") is None, "data": DATA_NAMES[item.data]})
        if o.give in ("breach", "none"):
            nobody = not able(item, setup.people)
            breaches.append({
                "item": item.id, "title": item.title, "to": item.owner,
                "reason": "nobody" if nobody else "late" if o.give == "breach" else "no_room",
                "date": (d.fix_due or item.launch or item.due or desk.days.day(d.last)).isoformat(),
                "finish": desk.date(finish) if finish is not None else None,
                "lands": lands.isoformat() if lands else None, "data": DATA_NAMES[item.data],
                "ruled_out": ruled_out(item, live, offered[item.id])})
        elif o.give != "base":
            entry = desk.give_details(item, o)
            entry["agreed"] = any(a.item == item.id and a.give == o.give and a.answer == "agreed" for a in live)
            entry["risk"] = DATA_NAMES[item.data]
            entry["late"] = after_promise.get(item.id)
            entry["if_no"] = None
            gives.append(entry)

    if counterfactuals:
        for entry in gives:
            if entry["agreed"] or time.monotonic() - clock > COUNTERFACTUAL_SECONDS:
                continue
            refusal = Answer(item=entry["item"], give=entry["give"], answer="refused")
            try:
                other = desk.best([*live, refusal], seconds=2)
            except TooHard:
                continue
            adds, drops = changes(best.chosen, other.chosen, desk.now, desk)
            missing = {b["item"] for b in breaches}
            entry["if_no"] = {"cost_change": other.cost - best.cost, "adds": adds, "drops": drops,
                              "worse": other.breach > best.breach,
                              "later": [a["item"] for a in adds if a["give"] in ("breach", "none") and a["item"] in missing],
                              "saved": [i.title for i, a in zip(desk.now, other.chosen)
                                        if i.id in missing and not a.breach],
                              "misses": sum(o.breach > 0 for o in other.chosen) - len(breaches)}

    untouched = desk.best([], seconds) if answers else best
    fits = all(o.give == "base" for o in untouched.chosen)
    vendor = sum(o.vendor for o in best.chosen)
    order = {"extend_fix": 0, "move_launch": 1, "vendor": 2, "light": 3, "late_answer": 4, "pause": 5}
    gives.sort(key=lambda g: (g["agreed"], order[g["give"]], g["item"]))
    return {
        "fits": fits, "nobody": [i.id for i in desk.now if not able(i, setup.people)], "proven": best.proven, "cost": best.cost,
        "pinch": desk.pinch(), "gives": gives, "breaches": breaches, "already_late": late,
        "late_answers": list(after_promise), "as_they_come": desk.as_they_come(), "done": done, "days": booked,
        "vendor": {"days": vendor, "money": vendor * setup.policy.vendor_rate, "budget": setup.policy.vendor_days},
        "weeks": week_columns(desk), "load": load(desk, booked), "split": split(desk, booked),
        "items": [describe(desk, i) for i in setup.items], "stale_answers": stale,
        "ends": desk.date(desk.days.count - 1),
    }


def ruled_out(item: Item, answers: list[Answer], offers: dict) -> list[dict]:
    """Why each way out of a missed date is closed: a red line, a refusal, or no room even then."""
    out = []
    for give in GIVES[item.kind]:
        if reason := barred(item, give):
            out.append({"give": give, "why": reason, "kind": "red_line"})
        elif any((a.item == item.id or give == "vendor") and a.give == give and a.answer == "refused" for a in answers):
            out.append({"give": give, "why": f"{item.owner if give != 'vendor' else 'Head of Security'} said no",
                        "kind": "refused"})
        elif give not in offers:
            out.append({"give": give, "why": "would not help inside these weeks", "kind": "no_help"})
        else:
            out.append({"give": give, "why": "still leaves too little room, or takes it from work that matters more",
                        "kind": "no_help"})
    return out


def week_columns(desk: Desk) -> list[dict]:
    out = []
    for w in range(desk.setup.weeks):
        monday = desk.setup.start + timedelta(days=7 * w)
        out.append({"monday": monday.isoformat(),
                    "holidays": sum(monday <= h <= monday + timedelta(days=4) for h in set(desk.setup.holidays))})
    return out


def load(desk: Desk, booked: list[dict]) -> list[dict]:
    out = []
    for name in desk.names:
        have = sum(desk.caps[name]) / 10
        used = sum(b["days"] for b in booked if b["person"] == name)
        out.append({"person": name, "available": round(have, 1), "booked": round(used, 1)})
    return out


def split(desk: Desk, booked: list[dict]) -> dict:
    kind = {i.id: i.kind for i in desk.setup.items}
    asked = {k: sum(i.days for i in desk.now if i.kind == k) for k in GIVES}
    planned = {k: round(sum(b["days"] for b in booked if kind[b["item"]] == k), 1) for k in GIVES}
    return {"asked": asked, "planned": planned}


def describe(desk: Desk, item: Item) -> dict:
    d = desk.dates[item.id]
    out = {"item": item.id, "later": d.later, "due": desk.date(d.hard), "promise": None, "level": None, "why": [],
           "note": None, "fix_due": None, "able": [p.name for p in able(item, desk.people)],
           "red_lines": [{"give": g, "why": r} for g in GIVES[item.kind] if (r := barred(item, g))]}
    if item.kind == "review":
        out["promise"] = desk.date(d.promise)
    if item.kind == "finding":
        lvl, why = level(item)
        out |= {"level": lvl, "why": why, "note": d.fix_note, "fix_due": d.fix_due.isoformat()}
    return out


def hire_options(setup: Setup, answers: list[Answer]) -> list[dict]:
    """The same weeks with one more pair of hands, for every kind of engineer already on the team."""
    share = HIRE_SECONDS / (1 + len({frozenset(p.skills) for p in setup.people}))
    before = make_plan(setup, answers, counterfactuals=False, seconds=share)
    out, seen = [], set()
    for p in setup.people:
        skills = tuple(sorted(p.skills))
        if skills in seen:
            continue
        seen.add(skills)
        extra = Person(name="New hire", skills=list(skills), days_per_week=4)
        while any(q.name == extra.name for q in setup.people):
            extra.name += "*"
        after = make_plan(setup.model_copy(update={"people": [*setup.people, extra]}), answers,
                          counterfactuals=False, seconds=share)
        now, then = ({(g["item"], g["give"]) for g in plan["gives"]} for plan in (before, after))
        out.append({"like": p.name, "skills": list(skills), "cost": after["cost"],
                    "saved": before["cost"] - after["cost"], "misses": len(after["breaches"]),
                    "proven": before["proven"] and after["proven"],
                    "no_longer_needed": [g for g in before["gives"] if (g["item"], g["give"]) not in then],
                    "needed_instead": [g for g in after["gives"] if (g["item"], g["give"]) not in now]})
    return sorted(out, key=lambda r: (r["misses"], r["cost"], len(r["skills"])))
