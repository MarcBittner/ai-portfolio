"""The sprint: what to stop, slow, fix or ask, what the bill really does, and whether the team has the hours."""
from datetime import UTC, datetime
from itertools import pairwise
from statistics import median
from typing import Literal, NamedTuple

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from . import billing
from .inputs import Facts, Person, Run
from .lineage import Lineage

MONTH_DAYS = 30.4
CADENCES = (0.25, 0.5, 1, 2, 3, 4, 6, 8, 12, 24)
MOST_SAVINGS = 12
FASTEST_SUSPEND = 60


class Attempt(NamedTuple):
    start: float
    end: float
    ok: bool
    error: str


def attempts(runs: list[Run]) -> dict[str, list[Attempt]]:
    """The tries at each job. Statements a moment apart are one try, and the last of them says whether it worked."""
    out: dict[str, list[Attempt]] = {}
    for r in sorted(runs, key=lambda r: r.start):
        if not r.node:
            continue
        mine = out.setdefault(r.node, [])
        if mine and r.start <= mine[-1].end + billing.SAME_RUN_SECONDS:
            was = mine.pop()
            mine.append(Attempt(was.start, max(was.end, r.end), r.ok, r.error or was.error))
        else:
            mine.append(Attempt(r.start, r.end, r.ok, r.error))
    return out


class Choices(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    priority: Literal["trust", "money"] = "trust"
    window_days: int = Field(default=45, ge=7, le=300)
    hours: dict[str, float] = Field(default={}, max_length=12)
    answers: dict[str, Literal["keep", "drop"]] = Field(default={}, max_length=200)
    pins: dict[str, bool] = Field(default={}, max_length=200)
    stop_anyway: list[str] = Field(default=[], max_length=20)


def every_text(hours: float) -> str:
    return f"{round(hours * 60)} min" if hours < 1 else "hour" if hours == 1 else f"{hours:g} h"


class Bill:
    """Replays the query history with some nodes stopped or slowed and some warehouses suspending sooner."""

    def __init__(self, facts: Facts):
        self.f = facts
        self.scale = MONTH_DAYS / facts.days
        self.tiers = [(t.up_to_million, t.per_million) for t in facts.team.prices.connector_rows]
        by: dict[str, dict[str | None, list]] = {}
        for r in facts.runs:
            by.setdefault(r.warehouse, {}).setdefault(r.node, []).append((r.start, r.end))
        self.by = {w: {n: np.array(v, float).T for n, v in ns.items()} for w, ns in by.items()}
        self.rate = {w: billing.CREDITS[facts.warehouses[w].size] * facts.team.prices.credit / 3600 for w in self.by}
        self.busy = {w: {n: float((v[1] - v[0]).sum()) for n, v in ns.items()} for w, ns in self.by.items()}
        self.cache: dict = {}
        self.thinned: dict = {}
        self.names = [*self.by, *(f"connector {c}" for c in facts.connectors)]

    def merged(self, w: str, stops: frozenset, slows: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
        starts, ends = [], []
        for n, (s, e) in self.by[w].items():
            if n in stops:
                continue
            if n in slows:
                node = self.f.nodes[n]
                carry = self.f.team.work_carried_over if node.raw or node.materialized == "incremental" else 0
                if (n, w, slows[n]) not in self.thinned:
                    self.thinned[n, w, slows[n]] = billing.thin(s, e, slows[n] * 3600, carry)
                s, e = self.thinned[n, w, slows[n]]
            starts.append(s)
            ends.append(e)
        return (np.concatenate(starts), np.concatenate(ends)) if starts else (np.empty(0), np.empty(0))

    def warehouse(self, w: str, stops: frozenset, slows: dict[str, float], suspend: float) -> float:
        here = self.by[w]
        key = (w, frozenset(stops & here.keys()),
               frozenset((n, h) for n, h in slows.items() if n in here and n not in stops), suspend)
        if key not in self.cache:
            s, e = self.merged(w, stops, slows)
            seconds = billing.billed_seconds(s, e, suspend, self.f.as_of)
            self.cache[key] = seconds * self.rate[w] * self.scale
        return self.cache[key]

    def connector(self, c: str, stops: frozenset) -> float:
        key = (c, frozenset(n for n in stops if self.f.nodes[n].connector == c))
        if key not in self.cache:
            rows = sum(n.rows for n in self.f.nodes.values() if n.connector == c and n.id not in stops)
            self.cache[key] = billing.connector_cost(rows, self.tiers)
        return self.cache[key]

    def touched(self, item: dict) -> set[str]:
        nodes = set(item["nodes"])
        rows = {f"connector {self.f.nodes[n].connector}" for n in nodes if item["kind"] in ("stop", "anyway")}
        return rows | {w for w, ns in self.by.items() if nodes & ns.keys() or item.get("warehouse") == w}

    def part(self, name: str, items: list[dict]) -> float:
        stops, slows, suspends = effect(items)
        if name in self.by:
            return self.warehouse(name, stops, slows, suspends.get(name, self.f.warehouses[name].suspend))
        return self.connector(name.removeprefix("connector "), stops)

    def parts(self, items: list[dict]) -> dict[str, float]:
        return {p: self.part(p, items) for p in self.names}

    def total(self, items: list[dict]) -> float:
        return sum(self.parts(items).values())

    def share(self, node: str) -> float:
        """The usual estimate: this job's part of the running time, times the bill."""
        money = 0.0
        for w, busy in self.busy.items():
            if node in busy and (whole := sum(busy.values())):
                money += self.warehouse(w, frozenset(), {}, self.f.warehouses[w].suspend) * busy[node] / whole
        n = self.f.nodes[node]
        if n.connector and n.rows:
            rows = sum(m.rows for m in self.f.nodes.values() if m.connector == n.connector)
            money += self.connector(n.connector, frozenset()) * n.rows / rows
        return money

    def day(self, w: str, items: list[dict], start: float) -> list[list[float]]:
        """Hours of one day in which the warehouse is on."""
        stops, slows, suspends = effect(items)
        s, e = self.merged(w, stops, slows)
        on = billing.sessions(s, e, suspends.get(w, self.f.warehouses[w].suspend), self.f.as_of)
        on = np.clip((on - start) / 3600, 0, 24)
        return [[round(a, 3), round(b, 3)] for a, b in on.tolist() if b > a]


def effect(items: list[dict]) -> tuple[frozenset, dict[str, float], dict[str, float]]:
    stops = frozenset(n for i in items if i["kind"] in ("stop", "anyway") for n in i["nodes"])
    slows = {n: i["to_hours"] for i in items if i["kind"].startswith("slow") for n in i["nodes"]}
    return stops, slows, {i["warehouse"]: FASTEST_SUSPEND for i in items if i["kind"] == "setting"}


class Team:
    def __init__(self, people: list[Person], hours: dict[str, float]):
        self.people = [(p.name, max(0.0, hours.get(p.name, p.hours)), {k.lower() for k in p.knows},
                        {k.lower() for k in p.learning}) for p in people]

    def options(self, item: dict) -> list[list[tuple[int, float]]]:
        """One person who knows it, or a pair: the one who knows gives half the hours, the learner all of them."""
        h, skill = item["hours"], item["skill"]
        know = [i for i, p in enumerate(self.people) if skill in p[2]]
        learn = [i for i, p in enumerate(self.people) if skill in p[3] and skill not in p[2]]
        return [[(i, h)] for i in know] + [[(i, h / 2), (j, h)] for i in know for j in learn]

    def assign(self, items: list[dict]) -> dict[str, list[tuple[int, float]]] | None:
        """The split that costs the fewest hours in total, or None when the work does not fit."""
        todo = sorted(((self.options(i), i) for i in items), key=lambda x: (len(x[0]), -x[1]["hours"], x[1]["id"]))
        floor = [0.0]
        for _, i in reversed(todo):
            floor.insert(0, floor[0] + i["hours"])
        best: tuple[float, dict | None] = (float("inf"), None)
        seen: dict = {}

        def place(k: int, left: tuple, spent: float, done: dict):
            nonlocal best
            if spent + floor[k] >= best[0] or sum(left) + 1e-9 < floor[k]:
                return
            if k == len(todo):
                best = (spent, dict(done))
                return
            if seen.get((k, left), float("inf")) <= spent or len(seen) > 20000:
                return
            seen[(k, left)] = spent
            for option in todo[k][0]:
                rest = list(left)
                for who, h in option:
                    rest[who] = round(rest[who] - h, 4)
                if min(rest) >= 0:
                    done[todo[k][1]["id"]] = option
                    place(k + 1, tuple(rest), spent + sum(h for _, h in option), done)

        place(0, tuple(round(p[1], 4) for p in self.people), 0.0, {})
        return best[1]


class Planner:
    def __init__(self, facts: Facts, choices: Choices):
        self.f, self.c = facts, choices
        self.line = Lineage(facts, choices.window_days, choices.answers)
        self.bill = Bill(facts)
        self.team = Team(facts.team.people, choices.hours)
        self.tries = attempts(facts.runs)
        self.failures = {n: bad for n, tries in self.tries.items() if (bad := [t for t in tries if not t.ok])}
        self.gap = {n: median(b.start - a.start for a, b in pairwise(t)) / 3600
                    for n, t in self.tries.items() if len(t) > 1}

    def skill(self, nodes) -> str:
        """Work on one system's data needs whoever knows that system; anything wider is dbt work."""
        systems = {self.f.nodes[n].connector or n.split(".")[-2] for n in self.line.up(nodes) if self.f.nodes[n].raw}
        return systems.pop().lower() if len(systems) == 1 else "dbt"

    def item(self, kind: str, name: str, title: str, nodes, skill: str, **more) -> dict:
        i = f"{kind}:{name}"
        base = getattr(self.f.team.hours, {"anyway": "stop"}.get(kind, kind).replace("-", "_"))
        return {"id": i, "kind": kind, "title": title, "nodes": sorted(nodes), "skill": skill,
                "hours": max(0.0, self.f.team.hours_by_item.get(i, base)), "share_of_bill": None,
                "failures": sum(len(self.failures.get(n, [])) for n in nodes), **more}

    def stop_items(self) -> list[dict]:
        out = []
        for group in self.line.dead_branches():
            ends = sorted((n for n in group if not self.f.nodes[n].children), key=lambda n: self.f.nodes[n].name)
            ends = ends or sorted(group)
            name = self.f.nodes[ends[0]].name
            rest = len(group) - 1
            last = max((d for n in group for d, _ in self.f.reads.get(n, [])), default=None)
            out.append(self.item(
                "stop", name, f"Stop {name}" + (f" and {rest} more that only it uses" if rest == 1 or len(ends) == 1 and
                                              rest else f" and {rest} more" if rest else ""),
                group, self.skill(group), last_read=str(last) if last else None,
                share_of_bill=sum(self.bill.share(n) for n in group)))
        for r in dict.fromkeys(self.c.stop_anyway):
            if r in self.line.needs and (nodes := self.line.branch(r)):
                out.append(self.item("anyway", r, f"Stop what serves {self.line.readers[r].name}", nodes,
                                     self.skill(nodes), share_of_bill=sum(self.bill.share(n) for n in nodes)))
        return out

    def promise(self, n: str) -> float:
        return min(self.line.readers[r].promise for r in self.line.needed_by[n])

    def others_wait(self, n: str, reader: str) -> float:
        """Hours that the slowest other load and build between the source and this reader add today."""
        path = (self.line.up([n]) | self.line.down([n])) & self.line.needs[reader]
        builds = [self.gap.get(m, 0) for m in path if m != n and not self.f.nodes[m].raw]
        loads = [self.f.connectors.get(self.f.nodes[m].connector, 0) / 60 for m in path if m != n]
        return max(builds, default=0) + (0 if self.f.nodes[n].raw else max(loads, default=0))

    def target(self, nodes) -> float:
        """Data can be as old as one load gap plus one build gap. So each may take half of the promise, and never more
        than the other steps leave of it."""
        most = min(min(p / 2, p - self.others_wait(n, r)) for n in nodes for r in self.line.needed_by[n]
                   for p in [self.line.readers[r].promise])
        return max((c for c in CADENCES if c <= most), default=0)

    def slow_items(self) -> list[dict]:
        out, builds = [], {}
        ran = {n for ns in self.bill.by.values() for n in ns if n}
        live = [n for n, by in self.line.needed_by.items() if by]
        for c, minutes in self.f.connectors.items():
            mine = [n for n in self.f.nodes if self.f.nodes[n].connector == c]
            used = [n for n in mine if n in live]
            if not used or not ran & set(mine) or not minutes:
                continue
            to, now = self.target(used), minutes / 60
            if to > now:
                share = sum(self.bill.share(n) - self.bill.connector(c, frozenset()) * self.row_share(n) for n in mine)
                out.append(self.item("slow-load", c, f"Load {c} every {every_text(to)}, not every {every_text(now)}",
                                     mine, c.lower(), from_hours=now, to_hours=to,
                                     promise=min(self.promise(n) for n in used), share_of_bill=share * (1 - now / to)))
        for n in live:
            # A model that fails now and then recovers on its next run; run it rarely and one failure is a late reader.
            if self.f.nodes[n].raw or len(self.tries.get(n, [])) < 3 or n in self.failures:
                continue
            gap = self.gap[n]
            now = min(CADENCES, key=lambda c: abs(c - gap))
            if (to := self.target([n])) > now and gap <= 36:
                builds.setdefault((now, to), []).append(n)
        for (now, to), nodes in sorted(builds.items()):
            share = sum(self.bill.share(n) for n in nodes) * (1 - now / to)
            out.append(self.item("slow-build", f"{now:g}h-to-{to:g}h",
                                 f"Rebuild {len(nodes)} models every {every_text(to)}, not every {every_text(now)}",
                                 nodes, "dbt", from_hours=now, to_hours=to,
                                 promise=min(self.promise(n) for n in nodes), share_of_bill=share))
        return out

    def row_share(self, n: str) -> float:
        node = self.f.nodes[n]
        total = sum(m.rows for m in self.f.nodes.values() if m.connector == node.connector)
        return node.rows / total if total else 0

    def setting_items(self) -> list[dict]:
        out = []
        for w in self.bill.by:
            have = self.f.warehouses[w]
            # Warehouses people query keep their cache by staying up, so only pipeline ones are touched.
            if not have.shared and (have.suspend == 0 or have.suspend > FASTEST_SUSPEND):
                was = f"{have.suspend:g} s" if have.suspend else "never"
                out.append(self.item("setting", w, f"Suspend {w} after {FASTEST_SUSPEND} s idle, not {was}", [],
                                     "snowflake", warehouse=w))
        return out

    def broken_jobs(self) -> tuple[list[dict], list[dict]]:
        """Failures count by how long a reader who was reading had data older than promised."""
        fixes, harmless = [], []
        for n, fails in self.failures.items():
            if n in self.line.dead:
                continue
            good = [t.end for t in self.tries[n] if t.ok]
            marks = [self.f.began, *good, self.f.as_of]
            late, late_now = {}, False
            for r in self.line.needed_by[n]:
                reader = self.line.readers[r]
                if reader.state != "recent":
                    continue
                over = [(b - a) / 3600 - reader.promise for a, b in pairwise(marks)]
                if hours := sum(o for o in over if o > 1):
                    late[reader.name] = hours
                    late_now = late_now or over[-1] > 0
            name = self.f.nodes[n].name
            error = next((r.error for r in reversed(fails) if r.error), "")
            if late:
                fixes.append(self.item("fix", name, f"Fix {name}", [n], self.skill([n]), error=error,
                                       hours_late=round(sum(late.values()), 1), late_now=late_now,
                                       late_for=sorted(late)))
            else:
                harmless.append({"name": name, "failures": len(fails), "error": error})
        return (sorted(fixes, key=lambda i: -i["hours_late"]), sorted(harmless, key=lambda x: -x["failures"]))

    def worth(self, saved: float, hours: float) -> float:
        """A year of savings less the cost of the hours."""
        return saved * 12 - hours * self.f.team.prices.engineer_hour

    def combinations(self, chosen: list[dict], savings: list[dict]) -> list[tuple[float, list[dict]]]:
        """Every combination with its worth. Savings depend on each other, so they are replayed, not added up.
        Each part of the bill is replayed only for the items that touch it."""
        touched = [self.bill.touched(i) for i in savings]
        masks = {p: sum(1 << k for k, t in enumerate(touched) if p in t) for p in self.bill.names}
        before = {p: self.bill.part(p, chosen) for p in masks}
        saved: dict[tuple[str, int], float] = {}
        out = []
        for mask in range(1, 1 << len(savings)):
            total = 0.0
            for p, relevant in masks.items():
                if not (here := mask & relevant):
                    continue
                if (p, here) not in saved:
                    group = [i for k, i in enumerate(savings) if here >> k & 1]
                    saved[p, here] = before[p] - self.bill.part(p, chosen + group)
                total += saved[p, here]
            group = [i for k, i in enumerate(savings) if mask >> k & 1]
            out.append((self.worth(total, sum(i["hours"] for i in group)), group))
        return sorted(out, key=lambda x: -x[0])

    def choose(self, items: list[dict], priority: str) -> list[dict]:
        pins = self.c.pins
        chosen: list[dict] = []
        for i in items:
            if (i["kind"] == "anyway" or pins.get(i["id"])) and self.team.assign(chosen + [i]) is not None:
                chosen.append(i)
        free = [i for i in items if i["kind"] != "anyway" and i["id"] not in pins]
        savings = [i for i in free if i["kind"] != "fix"]
        compared = sorted(savings, key=lambda i: -max(i["saving_alone"], i["share_of_bill"] or 0))[:MOST_SAVINGS]

        def fixes():
            for i in free:
                if i["kind"] == "fix" and self.team.assign(chosen + [i]) is not None:
                    chosen.append(i)

        def save():
            for value, group in self.combinations(chosen, compared):
                if value <= 0:
                    return
                if self.team.assign(chosen + group) is not None:
                    chosen.extend(group)
                    return

        for step in (fixes, save) if priority == "trust" else (save, fixes):
            step()
        return chosen

    def why_not(self, i: dict, chosen: list[dict]) -> str:
        if self.c.pins.get(i["id"]) is False:
            return "You took it out."
        gain = self.bill.total(chosen) - self.bill.total(chosen + [i])
        if i["kind"] not in ("fix", "anyway") and self.worth(gain, i["hours"]) <= 0 and not i["pinned"]:
            does = f"It would save ${gain:,.0f} more a month" if gain >= 0.5 else "It would not lower the bill"
            return f"{does}, so its {i['hours']:g} h do not pay back in a year."
        if self.team.assign(chosen + [i]) is None:
            who = [p[0] for p in self.team.people if i["skill"] in p[2]]
            if not who:
                return f"Nobody on the team knows {i['skill']}."
            return f"No hours left: it needs {i['hours']:g} h from {' or '.join(who)}."
        return f"Not among the {MOST_SAVINGS} largest savings, which are the ones compared."

    def plan(self) -> dict:
        fixes, harmless = self.broken_jobs()
        items = self.stop_items() + self.slow_items() + self.setting_items() + fixes
        now = self.bill.total([])
        for i in items:
            i["saving_alone"] = 0.0 if i["kind"] == "fix" else now - self.bill.total([i])
        for i in items:
            i["pinned"] = self.c.pins.get(i["id"])
        chosen = self.choose(items, self.c.priority)
        flip = "money" if self.c.priority == "trust" else "trust"
        turned = self.choose(items, flip)
        other = {"priority": flip, "saving": now - self.bill.total(turned),
                 "left_broken": [self.f.nodes[i["nodes"][0]].name for i in fixes if i not in turned]}
        after = self.bill.total(chosen)
        who = self.team.assign(chosen) or {}
        load = [0.0] * len(self.team.people)
        for i in items:
            i["chosen"] = i in chosen
            i["who"] = [{"name": self.team.people[p][0], "hours": h} for p, h in who.get(i["id"], [])]
            i["saving_in_plan"] = self.bill.total([x for x in chosen if x is not i]) - after if i["chosen"] else None
            i["why_not"] = "" if i["chosen"] else self.why_not(i, chosen)
            for p, h in who.get(i["id"], []):
                load[p] += h
        stops, _, _ = effect(chosen)
        parts, parts_after = self.bill.parts([]), self.bill.parts(chosen)
        day = (self.f.as_of // 86400 - 3) * 86400
        shown = max(day, self.f.began // 86400 * 86400)
        live_skills = {self.f.nodes[n].connector.lower() for n, by in self.line.needed_by.items()
                       if by and self.f.nodes[n].connector}
        spared = sum(i["failures"] for i in chosen if i["kind"] in ("stop", "anyway"))
        return {
            "today": str(self.f.today), "credit": self.f.team.prices.credit,
            "days": round(self.f.days, 1), "priority": self.c.priority,
            "window_days": self.c.window_days, "bill": now, "bill_after": after, "saving": now - after, "other": other,
            "share_total": sum(i["share_of_bill"] or 0 for i in chosen),
            "items": items, "broken": [self.reader(r) for r in self.line.broken_by(stops)],
            "questions": [self.question(r, now) for r in self.line.readers.values() if r.state == "unread"],
            "readers": [self.reader(r) for r in self.line.readers.values() if r.state != "unread"],
            "harmless": harmless, "hours_spared": round(spared / self.f.days * 14 * self.f.team.hours_per_failure, 1),
            "people": [{"name": p[0], "free": p[1], "used": round(load[k], 2), "knows": sorted(p[2]),
                        "learning": sorted(p[3]),
                        "only_one_for": sorted(s for s in p[2] & live_skills
                                               if sum(s in q[2] for q in self.team.people) == 1)}
                       for k, p in enumerate(self.team.people)],
            "bill_parts": [{"name": k, "now": v, "after": parts_after[k]} for k, v in parts.items()],
            "day": datetime.fromtimestamp(shown, UTC).strftime("%A %-d %B"),
            "awake": [{"name": w, "suspend": self.f.warehouses[w].suspend, "now": self.bill.day(w, [], shown),
                       "after": self.bill.day(w, chosen, shown)} for w in self.bill.by],
            "nodes": self.graph(items),
            "warnings": self.f.warnings + ([self.line.blind] if self.line.blind else []),
        }

    def reader(self, r) -> dict:
        branch = self.line.branch(r.id)
        away = {"kind": "anyway", "nodes": sorted(branch)}
        return {"id": r.id, "name": r.name, "owner": r.owner, "declared": r.declared, "state": r.state,
                "users": r.users[:5], "last_read": str(r.last_read) if r.last_read else None,
                "next_read": str(r.next_read) if r.next_read else None, "promise": r.promise,
                "promise_written": r.promise_written, "on": r.nodes, "nodes": sorted(branch),
                "saving_alone": self.bill.total([]) - self.bill.total([away]) if branch else 0.0,
                "share_of_bill": sum(self.bill.share(n) for n in branch), "stopped": r.id in self.c.stop_anyway,
                "failures": sum(len(self.failures.get(n, [])) for n in branch)}

    def question(self, r, now: float) -> dict:
        if self.line.counts(r):
            return {**self.reader(r), "answer": self.c.answers.get(r.id)}
        up = sorted(self.line.up(r.nodes) & self.line.dead)
        return {**self.reader(r), "nodes": up, "answer": "drop",
                "share_of_bill": sum(self.bill.share(n) for n in up),
                "saving_alone": now - self.bill.total([{"kind": "anyway", "nodes": up}])}

    def graph(self, items: list[dict]) -> dict:
        wanted = {n for i in items for n in i["nodes"]} | {n for ns in self.line.needs.values() for n in ns}
        wanted = {n for n in wanted if n in self.f.nodes}
        if len(wanted) > 400:
            wanted = {n for i in items if i["kind"] in ("stop", "anyway", "fix") for n in i["nodes"]}
        wanted = set(sorted(self.line.up(wanted))[:1500])
        return {n: {"name": self.f.nodes[n].name, "raw": self.f.nodes[n].raw,
                    "parents": [p for p in self.f.nodes[n].parents if p in wanted],
                    "readers": sorted(self.line.needed_by[n]), "failures": len(self.failures.get(n, []))}
                for n in sorted(wanted)}


def make_plan(facts: Facts, choices: Choices) -> dict:
    return Planner(facts, choices).plan()
