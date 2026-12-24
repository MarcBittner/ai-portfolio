"""The desk is a pure function of what the browser sends: the scores, the settings, the runs and the releases.
Nothing about a visitor is kept here, so a restart or a second visitor cannot change what one sees."""
from collections import defaultdict
from functools import lru_cache

from pydantic import BaseModel, Field

from . import sample, table, words
from .rules import MIN_GROUP, Row, both, bridge_of, judge_cell, leader_line

BATCH = 40
ADVICE_BELOW = 50


class Run(BaseModel):
    cell: str = Field(max_length=130)
    kind: str = Field(max_length=10)
    done: int = Field(ge=0, le=10000)


class State(BaseModel):
    csv: str | None = Field(None, max_length=1_000_000)
    start: int | None = Field(None, ge=2, le=10000)
    tolerance: float = Field(3, ge=1, le=10)
    price: float = Field(0.05, ge=0, le=100)
    runs: list[Run] = Field([], max_length=60)
    released: list[str] = Field([], max_length=60)


def cell_of(r: Row) -> str:
    return f"{r.work}|{r.skill}"


@lru_cache(maxsize=1)
def truth() -> dict:
    return {(r.session, r.skill): r for r in sample.load(hidden=True)}


class Desk:
    def __init__(self, state: State):
        self.state = state
        self.sample = state.csv is None
        self.rows = sample.load() if self.sample else table.parse(state.csv)
        self.start = state.start or (sample.START if self.sample else table.first_week_of_v4_alone(self.rows))
        self.by_cell = defaultdict(list)
        for r in self.rows:
            self.by_cell[cell_of(r)].append(r)
        self.judged = {c: judge_cell(rows, state.tolerance, self.start) for c, rows in self.by_cell.items()}
        self.partial = {}
        self.spent = 0
        for run in state.runs if self.sample else []:
            self._replay(run)

    def _replay(self, run: Run):
        got = self.judged.get(run.cell)
        if not got or not got["job"] or got["job"]["kind"] != run.kind:
            return
        todo = got["_rows"]
        done = min(run.done, len(todo))
        self.spent += done
        # A page mixes no scales: scores of an unfinished run are counted, never used.
        if done < len(todo):
            self.partial[run.cell] = done
            return
        for r in todo:
            full = truth()[r.session, r.skill]
            if run.kind == "keep":
                r.v3 = full.v3
            else:
                r.v4 = full.v4
            if run.kind == "more":
                r.human = r.human if r.human is not None else full.human
            r.late = run.kind != "more"
        self.judged[run.cell] = judge_cell(self.by_cell[run.cell], self.state.tolerance, self.start)

    def ready(self, cell: str) -> bool:
        got = self.judged[cell]
        return got["verdict"] in ("as_is", "bridge") or (got["verdict"] in ("rescore", "keep") and got["job"]["todo"] == 0)

    @property
    def released(self) -> list[str]:
        return [c for c in dict.fromkeys(self.state.released) if c in self.judged and self.ready(c)]

    def line(self, cell: str, customer: str, method: str | None = None) -> dict:
        got = self.judged[cell]
        rows = [r for r in self.by_cell[cell] if r.customer == customer]
        return leader_line(rows, method or got["methods"][customer], self.start, got["_bridge"], got["_shift"])

    def true_line(self, cell: str, customer: str) -> dict:
        rows = [truth()[r.session, r.skill] for r in self.by_cell[cell] if r.customer == customer]
        return leader_line(rows, "keep", self.start)

    def customers(self, cell: str) -> list[str]:
        return list(dict.fromkeys(r.customer for r in self.by_cell[cell]))

    def series(self, cell: str, customer: str) -> list[dict]:
        bridge = self.judged[cell]["_bridge"] if self.judged[cell]["verdict"] == "bridge" else None
        weeks = defaultdict(lambda: ([], []))
        people = set()
        for r in self.by_cell[cell]:
            if r.customer == customer:
                people.add(r.person)
                for box, value in zip(weeks[r.week], (r.v3, r.v4)):
                    if value is not None:
                        box.append(value)
        if len(people) < MIN_GROUP:
            return []
        mean = lambda v: round(sum(v) / len(v), 1) if v else None
        return [{"week": w, "v3": mean(old), "v4": mean(new),
                 "bridged": mean([bridge.to_old(v) for v in new]) if bridge and w >= self.start else None}
                for w, (old, new) in sorted(weeks.items())]

    def one_bridge_miss(self, cell: str) -> float | None:
        """How far off this kind of work would be with a single bridge fitted on all kinds of work."""
        skill = cell.split("|")[1]
        rows = [r for c, part in self.by_cell.items() if c.split("|")[1] == skill for r in part]
        bridge, here = bridge_of(rows), both(self.by_cell[cell])
        if not bridge or not here or len({r.work for r in both(rows)}) < 2:
            return None
        return round(sum(bridge.to_old(r.v4) - r.v3 for r in here) / len(here), 1)

    def view_cell(self, cell: str) -> dict:
        got = self.judged[cell]
        work, skill = cell.split("|")
        job = got["job"] and {**got["job"], "done": self.partial.get(cell, 0),
                              "cost": round(got["job"]["todo"] * self.state.price, 2)}
        ready = self.ready(cell)
        lines = [{"customer": c, "raw": self.line(cell, c, "raw"), "plan": self.line(cell, c) if ready else None}
                 for c in self.customers(cell)]
        out = {k: v for k, v in got.items() if not k.startswith("_")}
        out |= {"id": cell, "work": work, "skill": skill, "ready": ready, "released": cell in self.released,
                "job": job, "lines": lines}
        return out | words.explain(out, self.state.tolerance, self.start)

    def view(self) -> dict:
        cells = [self.view_cell(c) for c in self.by_cell]
        told = [(abs(ln["raw"]["change"] - ln["plan"]["change"]), c["id"], ln["customer"]) for c in cells for ln in c["lines"]
                if c["verdict"] in ("as_is", "bridge") and ln["plan"] and ln["plan"]["change"] is not None and ln["raw"]["change"] is not None
                and ln["plan"]["word"] != ln["raw"]["word"]]
        lead = max(told, default=None)
        return {
            "sample": self.sample, "start": self.start, "last": max(r.week for r in self.rows),
            "works": list(dict.fromkeys(c["work"] for c in cells)), "skills": list(dict.fromkeys(c["skill"] for c in cells)),
            "customers": list(dict.fromkeys(r.customer for r in self.rows)),
            "people": len({r.who for r in self.rows}), "scores": len(self.rows), "cells": cells,
            "lead": lead and {"cell": lead[1], "customer": lead[2]},
            "spent": {"scores": self.spent, "cost": round(self.spent * self.state.price, 2)},
            "check": self.check() if self.released and self.sample else None,
        }

    def detail(self, cell: str) -> dict:
        return {"series": {c: self.series(cell, c) for c in self.customers(cell)},
                "pairs": [[r.v4, r.v3] for r in both(self.by_cell[cell])][:400],
                "one_bridge_miss": self.one_bridge_miss(cell)}

    def _advice(self, cell: str, method: str) -> tuple[int, int]:
        """People told "practise this next" or not, against what v3 would have told them."""
        bridge = self.judged[cell]["_bridge"]
        now, old = defaultdict(list), defaultdict(list)
        for r in self.by_cell[cell]:
            if r.week >= self.start and r.v4 is not None:
                old[r.who].append(truth()[r.session, r.skill].v3)
                now[r.who].append(bridge.to_old(r.v4) if method == "bridge" else r.v4)
        low = lambda v: sum(v) / len(v) < ADVICE_BELOW
        return sum(low(now[w]) != low(old[w]) for w in now), len(now)

    def trial(self) -> dict:
        """What leaders would read if v4 went out everywhere today, unchanged."""
        lines, compared = [], 0
        for cell in self.by_cell:
            for c in self.customers(cell):
                raw = self.line(cell, c, "raw")
                right = self.true_line(cell, c) if self.sample else self.line(cell, c) if self.ready(cell) else None
                if raw["change"] is None or right is None or right["change"] is None:
                    continue
                compared += 1
                if raw["word"] != right["word"]:
                    lines.append({"cell": cell, "customer": c, "raw": raw, "right": right})
        lines.sort(key=lambda x: -abs(x["raw"]["change"] - x["right"]["change"]))
        advice = [self._advice(c, "raw") for c in self.by_cell] if self.sample else []
        return {"wrong": lines, "of": compared,
                "advice": {"wrong": sum(a for a, _ in advice), "of": sum(b for _, b in advice)} if advice else None}

    def check(self) -> dict:
        """The released pages against the v3 scores of the held weeks, which the plan never saw.
        A skill kept on v3 shows those very scores, so its lines are named and not counted as a match."""
        same, other, advice, kept = 0, [], [0, 0], 0
        for cell in self.released:
            verdict = self.judged[cell]["verdict"]
            if verdict == "keep":
                kept += len(self.customers(cell))
                continue
            for c in self.customers(cell):
                line, right = self.line(cell, c), self.true_line(cell, c)
                if line["change"] is None:
                    continue
                if line["word"] == right["word"]:
                    same += 1
                else:
                    other.append({"cell": cell, "customer": c, "plan": line, "right": right})
            if verdict != "rescore":
                wrong, of = self._advice(cell, verdict)
                advice = [advice[0] + wrong, advice[1] + of]
        return {"same": same, "of": same + len(other), "other": other, "kept": kept, "advice": {"wrong": advice[0], "of": advice[1]}}
