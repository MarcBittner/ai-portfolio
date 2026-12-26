"""Puts the start, the changes and the people together into one answer for Monday morning."""
import csv
import io
from math import inf

from .clock import DEFAULT_SECONDS, loops
from .files import Platform, Refused, read
from .fixes import AREAS, Fix, State, describe, diff, finish, look, options, parse_fix, patch, search, without_ignored
from .rules import asks
from .staff import Person, Project, staff

STAFFED_SETS = 60


def read_seconds(text: str) -> dict[str, float]:
    out = {}
    for i, row in enumerate(csv.reader(io.StringIO(text)), 1):
        if not row or not "".join(row).strip() or row[0].strip() == "workload":
            continue
        try:
            out[row[0].strip()] = t = float(row[1])
        except (IndexError, ValueError):
            raise Refused(f"Start times, line {i}: write it as namespace/name,seconds.") from None
        if not 0 <= t <= 86_400:
            raise Refused(f"Start times, line {i}: seconds must be between 0 and 86400.")
    return out


def _still_fits(p: Platform, f: Fix) -> bool:
    if f.kind in ("exempt", "ignore"):
        return any(h.id == f.a for h in p.webhooks)
    if f.kind == "direct":
        return bool(p.node_files)
    w = p.workloads.get(f.a)
    if f.kind == "move":
        return bool(w) and any(c.host == f.b for c in w.containers)
    if f.kind == "secret":
        return bool(w) and any(v.text("csi", "volumeAttributes", "secretProviderClass") == f.b for v in w.pod.list("volumes"))
    return bool(w) and any(c.init and c.name == f.b for c in w.containers)


def _time(t: float) -> float | None:
    return None if t == inf else round(t, 1)


def _picture(s: State) -> dict:
    return {w: {"ready": _time(t), "steps": [x | {"from": _time(x["from"]), "up": _time(x["up"]), "to": _time(x["to"])} for x in s.steps[w]]}
            for w, t in s.ready.items()}


class Desk:
    def __init__(self, q):
        self.q, self.seconds = q, read_seconds(q.seconds)
        self.days = {k: q.fixes[k].days for k in AREAS}
        self.allowed = {k for k in AREAS if q.fixes[k].allowed}
        try:
            self.p = read(q.files)
            self.asks = asks(self.p)
            self.hard = frozenset(q.hard) & {a["id"] for a in self.asks}
            self.now = self.look(frozenset())
        except (AttributeError, TypeError, ValueError, KeyError):
            raise Refused("One of the objects in these files does not have the shape Kubernetes expects. Check it with kubectl apply --dry-run=client.") from None
        self.people = [Person(x.name, tuple(x.knows), x.free, x.nights, x.project, x.days) for x in q.people]
        self.projects = [Project(x.name, x.week_cost, x.copies) for x in q.projects]

    def look(self, fixes) -> State:
        return look(self.p, fixes, self.seconds, self.hard, self.q.boot_host)

    def staff(self, fixes) -> dict:
        jobs = [(f.id, AREAS[f.kind], self.days[f.kind]) for f in sorted(fixes)]
        return staff(jobs, self.people, self.projects, self.q.max_nights)

    def plan(self, s: State) -> dict:
        crew, minutes = self.staff(s.fixes), finish(s.ready) / 60
        return {
            "fixes": [describe(f, self.q.boot_host) | {"days": self.days[f.kind], "who": crew["who"].get(f.id, "")} for f in sorted(s.fixes)],
            "days": sum(self.days[f.kind] for f in s.fixes), "minutes": None if minutes == inf else round(minutes, 1),
            "in_time": minutes <= self.q.target_minutes, "staff": crew,
            "slowest": max(s.ready, key=lambda w: s.ready[w]), "loops": len(s.loops),
        }

    @staticmethod
    def rank(x: dict) -> tuple:
        return (not x["staff"]["ok"], not x["in_time"], x["staff"]["cost"], x["days"], x["minutes"])

    def best(self, now: State, allowed: set[str]) -> tuple[dict | None, bool]:
        found, cut = search(self.p, now, allowed, self.days, self.seconds, self.hard, self.q.boot_host)
        plans = [self.plan(s) for s in found[:STAFFED_SETS]]
        return min(plans, key=self.rank) if plans else None, cut or len(found) > STAFFED_SETS

    def blocked(self, now: State) -> list[dict]:
        """What still goes round when each link that an allowed change can cut is gone."""
        out = []
        for x in now.loops:
            left = [n for n in x["links"] if not any(f.kind in self.allowed for f in options(self.p, [n], self.q.boot_host))]
            out += [{"members": y["members"], "who": n.who, "why": n.why, "line": n.line}
                    for y in loops(left, dict.fromkeys(x["members"], inf)) for n in y["links"][:1]]
        return out

    def answer(self) -> dict:
        q, p = self.q, self.p
        now = self.now
        chosen = without_ignored(f for f in map(parse_fix, q.chosen) if _still_fits(p, f))
        after = self.look(chosen)
        advice = loosened = None
        cut = False
        if now.loops:
            advice, cut = self.best(now, self.allowed)
            if shut := set(AREAS) - self.allowed:
                other, _ = self.best(now, self.allowed | shut)
                if other and (not advice or self.rank(other)[:4] < self.rank(advice)[:4]):
                    loosened = other
        out = {
            "workloads": [{"id": w.id, "kind": w.kind, "line": w.node.line, "seconds": self.seconds.get(w.id, DEFAULT_SECONDS),
                           "guessed": w.id not in self.seconds} for w in p.workloads.values()],
            "now": _picture(now), "after": _picture(after),
            "back_now": sum(t < inf for t in now.ready.values()), "back_after": sum(t < inf for t in after.ready.values()),
            "minutes_now": _time(finish(now.ready) / 60), "loops_now": len(now.loops),
            "loops": [self._loop(x) for x in after.loops], "chosen": [f.id for f in sorted(chosen)], "mine": self.plan(after),
            "advice": advice, "loosened": loosened, "cut": cut, "blocked": [] if advice else self.blocked(now), "asks": self.asks, "hard": sorted(self.hard),
            "outside": now.outside, "notes": p.notes, "diff": "", "files": "", "checked": False,
        }
        if chosen:
            changed = patch(p, chosen, q.boot_host)
            again = look(read(changed), (), self.seconds, self.hard, q.boot_host)
            out |= {"files": changed, "diff": diff(p.text, changed), "checked": again.ready == after.ready}
        return out

    def _loop(self, x: dict) -> dict:
        lines = self.p.text.splitlines()
        links = {}
        for n in x["links"]:
            links.setdefault((n.who, n.on, n.rule), {
                "who": n.who, "on": list(n.on), "rule": n.rule, "why": n.why, "line": n.line, "text": lines[n.line - 1].strip()[:160]})
        cuts = [describe(f, self.q.boot_host) | {"days": self.days[f.kind], "allowed": f.kind in self.allowed} for f in options(self.p, x["links"], self.q.boot_host)]
        return {"members": x["members"], "behind": x["behind"], "links": list(links.values()), "options": cuts}
