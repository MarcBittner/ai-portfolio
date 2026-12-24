"""Ties the pieces together: run the agreed questions, compare with the pilot, find the plan, write the note."""
import json
from functools import cache
from pathlib import Path

from .index import Index, holds
from .models import KNOBS, Document, Question, Workspace
from .plan import Advice, Outcome, Plan, changes, choose, days_between
from .trace import Trace, trace

DATA = Path(__file__).parent / "data"
FIXED_TOKENS = 300  # instructions and the question itself, sent with every prompt


def sample() -> Workspace:
    raw = json.loads((DATA / "pilot.json").read_text(encoding="utf-8"))
    raw["documents"] = [read_document(p) for p in sorted(DATA.glob("*.md"))]
    return Workspace.model_validate(raw)


def read_document(path: Path) -> Document:
    head, text = path.read_text(encoding="utf-8").split("\n\n", 1)
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    replaced = fields["Replaced by"]
    return Document(id=path.stem, title=fields["Title"], readers=fields["Readers"].split(", "),
                    replaced_by=None if replaced == "-" else replaced, text=text)


class Desk:
    """One workspace, held only while a request is answered."""

    def __init__(self, workspace: Workspace):
        self.w = workspace
        self.docs = {d.id: d for d in workspace.documents}
        self.pilot = workspace.pilot.model_dump()
        self.working = [q for q in workspace.questions if not q.held_back]
        self._indexes: dict[str, Index] = {}
        self._holds = cache(holds)  # lives and dies with this desk

    def index(self, pieces: str) -> Index:
        if pieces not in self._indexes:
            self._indexes[pieces] = Index(self.w.documents, pieces, self.w.glossary)
        return self._indexes[pieces]

    def trace(self, q: Question, config: dict) -> Trace:
        index, glossary = self.index(config["pieces"]), config["glossary"]
        again = {"rerank": lambda short: index.rerank(q, glossary, short)} if config["rerank"] == "on" else {}
        return trace(q, config, index.rank(q, config["search"], glossary), self.docs,
                     lambda c: index.coverage(q, glossary, c), holds=self._holds, **again)

    def traces(self, config: dict, questions: list[Question]) -> dict[str, Trace]:
        return {q.id: self.trace(q, config) for q in questions}

    def monthly_cost(self, traces: dict[str, Trace]) -> float:
        """Prompt text only. A declined question never reaches the model."""
        tokens = sum(0 if t.declined else FIXED_TOKENS + sum(c.tokens for c in t.prompt) for t in traces.values())
        return tokens / max(1, len(traces)) * self.w.questions_per_month * self.w.price_per_million / 1_000_000

    def judge(self, config: dict) -> Outcome:
        """Working questions only: the held-back ones must not steer the choice."""
        traces = self.traces(config, self.working)
        return Outcome({i for i, t in traces.items() if not t.ok}, self.monthly_cost(traces))

    def advise(self) -> Advice:
        return choose(self.pilot, self.w.effort, self.w.teams, {q.id: q.team for q in self.working}, self.judge,
                      self.w.days_left, self.w.cost_ceiling, self.keeps_filter_rule)

    def keeps_filter_rule(self, config: dict) -> bool:
        """Restricted text must be filtered, whatever the questions happen to show."""
        restricted = any(not d.open_to(t.name) for d in self.docs.values() for t in self.w.teams)
        return not restricted or config["permission"] in (
            ["before"] if self.w.filter_rule == "search" else ["after", "before"])

    # What the screens show

    def run(self, config: dict) -> dict:
        now, was = self.traces(config, self.w.questions), self.traces(self.pilot, self.w.questions)
        cost = self.monthly_cost({q.id: now[q.id] for q in self.working} or now)
        teams = self.teams(config, now, cost)
        return {
            "questions": [self._question(q, now[q.id], was[q.id]) for q in self.w.questions],
            "teams": teams,
            "people": sum(t.people for t in self.w.teams),
            "people_open": sum(t["people"] for t in teams if t["open"]),
            "failed": sum(not t.ok for t in now.values()),
            "leaks": sum(bool(t.leaked) for t in now.values()),
            "cost": round(cost, 2),
            "days": days_between(self.pilot, config, self.w.effort),
            "changes": changes(self.pilot, config),
        }

    def _question(self, q: Question, t: Trace, was: Trace) -> dict:
        def passage(c):
            d = self.docs[c.doc]
            return {"document": d.title, "text": c.text, "answers": c.id in t.evidence, "outdated": bool(d.replaced_by),
                    "forbidden": not d.open_to(q.team)}
        return {"id": q.id, "ok": t.ok, "was_ok": was.ok, "steps": t.steps, "lost_at": t.lost_at, "reason": t.reason,
                "declined": t.declined, "prompt": [passage(c) for c in t.prompt],
                "removed": [self.docs[c.doc].title for c in t.removed]}

    def teams(self, config: dict, traces: dict[str, Trace], cost: float) -> list[dict]:
        """Held-back questions count here: they check the choice after it is made."""
        rows = []
        for team in self.w.teams:
            own = [q.id for q in self.w.questions if q.team == team.name]
            failing = [i for i in own if not traces[i].ok]
            opens = False
            if not self.keeps_filter_rule(config):
                why = ("The filter rule asks for a permission filter inside the search."
                       if self.w.filter_rule == "search" else "No permission filter stands before the prompt.")
            elif cost > self.w.cost_ceiling:
                why = "The monthly cost is over the ceiling."
            elif not own:
                why = "No agreed question comes from this team."
            elif failing:
                why = f"{len(failing)} of {len(own)} agreed questions fail."
            else:
                opens = True
                why = f"All {len(own)} agreed questions pass."
            rows.append({"name": team.name, "people": team.people, "failing": failing, "asked": len(own), "why": why,
                         "open": opens})
        return rows

    def plan(self) -> dict:
        a = self.advise()
        by_id = {q.id: q for q in self.working}
        return {
            "by_date": self._plan(a.by_date),
            "full": a.full and self._plan(a.full),
            "over_ceiling": a.over_ceiling and self._plan(a.over_ceiling),
            "stuck": [{"id": i, "reason": self._best_reason(by_id[i], a.by_date.config)} for i in a.stuck],
            "single": self._single_changes(),
            "tried": a.tried,
        }

    def _best_reason(self, q: Question, config: dict) -> str:
        return self.trace(q, config).reason or "It fails under every combination that keeps the rules."

    def _plan(self, p: Plan) -> dict:
        held = self.traces(p.config, [q for q in self.w.questions if q.held_back])
        traces = self.traces(p.config, self.w.questions)
        teams = [t for t in self.teams(p.config, traces, p.cost) if t["open"]]
        return {"config": p.config, "days": p.days, "cost": round(p.cost, 2), "teams": [t["name"] for t in teams],
                "people": sum(t["people"] for t in teams), "failed": sorted(p.failed, key=self._order),
                "held_back": {"asked": len(held), "failed": [i for i, t in held.items() if not t.ok]},
                "changes": self.reasons(p.config)}

    def _order(self, question_id: str) -> int:
        return next(n for n, q in enumerate(self.w.questions) if q.id == question_id)

    def reasons(self, config: dict) -> list[dict]:
        """For each change: which working questions fail again when only that change is taken out."""
        good = {i for i, t in self.traces(config, self.working).items() if t.ok}
        rows = []
        for knob in changes(self.pilot, config):
            without = {**config, knob: self.pilot[knob]}
            traces = self.traces(without, self.working)
            rows.append({"knob": knob, "from": self.pilot[knob], "to": config[knob],
                         "days": self.w.effort[knob][str(config[knob])],
                         "without": [i for i, t in traces.items() if i in good and not t.ok],
                         "rule": self.keeps_filter_rule(config) and not self.keeps_filter_rule(without)})
        return rows

    def _single_changes(self) -> list[dict]:
        before = self.traces(self.pilot, self.working)
        rows = []
        for knob, options in KNOBS.items():
            for option in options:
                if option == self.pilot[knob]:
                    continue
                after = self.traces({**self.pilot, knob: option}, self.working)
                rows.append({"knob": knob, "to": option, "days": self.w.effort[knob][str(option)],
                             "fixes": [i for i, t in after.items() if t.ok and not before[i].ok],
                             "breaks": [i for i, t in after.items() if not t.ok and before[i].ok],
                             "leaks": sum(bool(t.leaked) for t in after.values()) -
                             sum(bool(t.leaked) for t in before.values())})
        return rows
