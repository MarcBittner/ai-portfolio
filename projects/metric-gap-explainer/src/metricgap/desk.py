"""The desk: four reports of one metric, the questions they answer differently, and the definition that settles them.

It keeps nothing. The browser sends the answers with every request, so visitors cannot disturb each other and a
restart loses nothing.
"""

from __future__ import annotations

from importlib.resources import files

import yaml

from . import bridge, dbt_project, sqlmodel
from .bridge import SECONDS, Difference
from .engine import Engine, within
from .sqlmodel import Query, Unsupported, align

HERE = files("metricgap")


class Desk:
    def __init__(self):
        self.engine = Engine()
        self.catalog = yaml.safe_load(HERE.joinpath("catalog.yml").read_text())
        self.sql = {r: HERE.joinpath("reports", f"{r}.sql").read_text() for r in self.catalog["reports"]}
        self.first = self.catalog["sent_to_customers"]
        first = sqlmodel.parse(self.sql[self.first], self.engine)
        self.reports = {r: align(sqlmodel.parse(s, self.engine), first) for r, s in self.sql.items()}
        self.written = {r: self.engine.as_written(s) for r, s in self.sql.items()}
        self.plans = {p: (n, g) for p, n, g in self.engine.rows("SELECT * FROM silver.plans ORDER BY plan_id")}
        self.questions = {q["key"]: q for q in self.catalog["questions"]}
        self.differences: dict[str, Difference] = {}
        for q in self.reports.values():
            for d in bridge.differences(first, q):
                self.differences[d.key] = d
        self.unasked = [k for k in self.differences if k not in self.questions]
        self.settled = {k: q["settled"] for k, q in self.questions.items() if q.get("settled")}

    # ---- answers

    def _checked(self, answers: dict[str, str]) -> dict[str, str]:
        for key, report in answers.items():
            if key not in self.questions or report not in self.questions[key]["answers"]:
                raise Unsupported(f"There is no answer {report!r} to a question {key!r}."[:200])
        return answers

    def _with(self, answers: dict[str, str]) -> Query:
        q = self.reports[self.first].clone()
        for key, report in answers.items():
            self.differences[key].apply(q, self.reports[report])
        return q

    def definition(self, answers: dict[str, str]) -> Query | None:
        self._checked(answers)
        return self._with(answers) if len(answers) == len(self.questions) else None

    def _query(self, name: str, answers: dict[str, str]) -> Query:
        if name == "definition":
            settled = self.definition(answers)
            if settled is None:
                raise Unsupported("Answer every question first. Then there is a definition to compare with.")
            return settled
        if name not in self.reports:
            raise Unsupported("There is no such report.")
        return self.reports[name]

    def _name(self, name: str) -> str:
        return "Settled definition" if name == "definition" else self.catalog["reports"][name]["name"]

    # ---- the page

    def view(self, answers: dict[str, str], notices: list[str] = ()) -> dict:
        settled = self.definition(answers)
        impact = self._impact(settled, answers) if settled else []
        return {
            "metric": self.catalog["metric"], "month": self.catalog["month"], "meaning": self.catalog["meaning"],
            "reports": [self._report(r, settled) for r in self.reports],
            "questions": [self._question(k, answers) for k in self.questions],
            "definition": settled and {"value": self.engine.measure(settled).total, "sql": sqlmodel.render(settled)},
            "impact": impact,
            "gates": self._gates(settled, answers, impact, notices),
        }

    def _report(self, r: str, settled: Query | None) -> dict:
        q = self.reports[r]
        repeats = self.engine.repeats(q)
        return {"id": r, **self.catalog["reports"][r], "value": self.engine.measure(q).total, "sql": self.sql[r],
                "repeats": sum(x.rows for x in repeats),
                "differs": len(bridge.differences(settled, q)) if settled else None}

    def _question(self, key: str, answers: dict[str, str]) -> dict:
        q = self.questions[key]
        difference = self.differences[key]
        options = []
        for report, label in q["answers"].items():
            mine = self._with({**answers, key: report})
            same = [r for r, other in self.reports.items() if all(p.get(other) == p.get(self.reports[report]) for p in difference.parts)]
            options.append({"answer": report, "label": label, "value": self.engine.measure(mine).total,
                            "repeats": sum(x.rows for x in self.engine.repeats(mine)),
                            "reports": [self.catalog["reports"][r]["name"] for r in same],
                            "sql": self._sql_of(difference, self.reports[report])})
        return {"key": key, "ask": q["ask"], "why": q["why"], "answer": answers.get(key), "settled_before": "settled" in q,
                "options": options}

    @staticmethod
    def _sql_of(d: Difference, q: Query) -> list[str]:
        """The lines of SQL one difference stands for, or what their absence means."""
        lines = []
        for p in d.parts:
            value, kind = p.get(q), p.path[1]
            if value is None:
                lines.append(f"{p.path[0]}: no filter" if kind == "where" else f"{p.path[0]}: no {kind} {'.'.join(p.path[2:3])}".strip())
            elif kind == "join":
                lines.append(f"{value} JOIN {p.path[2]}" if p.path[-1] == "kind" else
                             " AND ".join(value) if p.path[-1] == "on" else f"{value.kind} JOIN {value.relation} ON {' AND '.join(value.on)}")
            elif kind == "where":
                lines.append(" AND ".join(value))
            elif kind == "cte":
                lines.append(f"{p.path[0]} AS ({sqlmodel.render_node(value, q)})")
            elif kind == "from":
                lines.append(f"FROM {value[0]}" + "".join(f" {k} JOIN {r} ON {' AND '.join(on)}" for r, k, on in value[1]))
            elif kind == "group":
                lines.append("GROUP BY " + ", ".join(value) if value else "no GROUP BY")
            else:
                lines.append(f"{value} AS {p.path[2]}")
        return [x.replace("CAST('", "DATE '").replace("' AS DATE)", "'") for x in dict.fromkeys(lines)]

    # ---- explaining

    def compare(self, left: str, right: str, answers: dict[str, str]) -> dict:
        self._checked(answers)
        a, b = self._query(left, answers), self._query(right, answers)
        return {"left": self._name(left), "right": self._name(right), **self._explained(a, b)}

    def _explained(self, a: Query, b: Query) -> dict:
        found = bridge.explain(a, b, self.engine)
        b = align(b, a)
        start, end = round(found.start.total, 2), round(found.end.total, 2)
        points = _adding_up([s.total for s in found.steps], round(end - start, 2))
        steps = []
        for step, p in zip(found.steps, points, strict=True):
            steps.append({"key": step.key, "points": p, "ask": self.questions.get(step.key, {}).get("ask"),
                          "from": self._answer(step.difference, a), "to": self._answer(step.difference, b),
                          "from_sql": self._sql_of(step.difference, a), "to_sql": self._sql_of(step.difference, b),
                          "repeats": self._repeats_added(a, b, step.difference)})
        steps.sort(key=lambda s: -abs(s["points"]))
        return {"start": start, "end": end, "steps": steps}

    def _answer(self, d: Difference, q: Query) -> str | None:
        known = self.questions.get(d.key)
        if not known:
            return None
        return next((label for r, label in known["answers"].items()
                     if all(p.get(self.reports[r]) == p.get(q) for p in d.parts)), None)

    def _repeats_added(self, a: Query, b: Query, d: Difference) -> dict | None:
        """Which side of a difference counts rows twice, if one does."""
        before, after = (sum(r.rows for r in self.engine.repeats(q)) for q in (a, bridge.mix(a, b, [d])))
        if before == after:
            return None
        return {"side": "left" if before > after else "right", "rows": abs(before - after)}

    # ---- what the change does to customers

    def _impact(self, settled: Query, answers: dict[str, str]) -> list[dict]:
        sent = self.reports[self.first]
        found = bridge.explain(sent, settled, self.engine)
        out = []
        for plan, (name, guaranteed) in self.plans.items():
            before, after = found.start.plans[plan], found.end.plans[plan]
            falls = before >= guaranteed > after
            needs = abs(after - before) >= self.catalog["notice_from_points"] or falls
            reasons = sorted(((s.plans[plan], s) for s in found.steps), key=lambda x: -abs(x[0]))
            out.append({"plan": plan, "name": name, "before": before, "after": after, "guaranteed": guaranteed,
                        "falls_below": falls, "notice": needs,
                        "text": self._notice(name, before, after, guaranteed, falls, reasons, settled) if needs else None})
        return sorted(out, key=lambda p: (not p["falls_below"], -abs(p["after"] - p["before"])))

    def _notice(self, name, before, after, guaranteed, falls, reasons, settled) -> str:
        lines = [f"{name}: your {self.catalog['metric'].lower()} for {self.catalog['month']} changes from "
                 f"{before:.1f}% to {after:.1f}%.", "Why:"]
        for points, step in reasons:
            was, now = self._answer(step.difference, self.reports[self.first]), self._answer(step.difference, settled)
            way = "lower" if points < 0 else "higher"
            lines.append(f"- {abs(points):.1f} points {way}. {self.questions[step.key]['ask']} Before: {_lower(was)}. Now: {_lower(now)}.")
        if falls:
            lines.append(f"This is below the {guaranteed:.0f}% your contract guarantees. The old number was above it.")
        return "\n".join(lines)

    # ---- the gate

    def _gates(self, settled, answers, impact, notices) -> list[dict]:
        left = len(self.questions) - len(answers)
        out = [{"key": "answered", "ok": left == 0, "name": "Every question is answered",
                "text": "All answered." if left == 0 else f"{left} still open."}]
        waiting = {"ok": False, "text": "Waits for the answers."}
        if settled is None:
            return out + [{"key": k, "name": n, **waiting} for k, n in (
                ("repeats", "No row is counted twice"), ("explained", "Every report is explained"),
                ("notices", "Customers hear it from us first"))]
        repeats = self.engine.repeats(settled)
        out.append({"key": "repeats", "ok": not repeats, "name": "No row is counted twice", "text":
                    "Each member is matched to one coverage row." if not repeats else
                    " ".join(f"The join to {r.relation} repeats {r.rows} rows, and {' and '.join(r.repeated)} is summed after it." for r in repeats)})
        rest = max(self._left_over(r, settled) for r in self.reports)
        out.append({"key": "explained", "ok": rest < 0.005, "name": "Every report is explained",
                    "text": f"{len(self.reports)} reports run as written. The differences found leave {rest:.2f} points unexplained."})
        missing = [p["name"] for p in impact if p["notice"] and p["plan"] not in notices]
        told = sum(p["notice"] for p in impact)
        if missing:
            text = f"{len(missing)} of {told} plans still need a notice: {', '.join(missing)}."
        elif told:
            text = f"{told} {'notice' if told == 1 else 'notices'} ready."
        else:
            text = "No plan needs a notice."
        out.append({"key": "notices", "ok": not missing, "name": "Customers hear it from us first", "text": text})
        return out

    def _left_over(self, report: str, settled: Query) -> float:
        """The report's own SQL is run as it stands. What do the definition and the differences found not account for?"""
        found = bridge.explain(settled, self.reports[report], self.engine)
        return max(abs(value - found.start.plans[plan] - sum(s.plans[plan] for s in found.steps))
                   for plan, value in self.written[report].items())

    def project(self, answers: dict[str, str], notices: list[str]) -> dict:
        view = self.view(answers, notices)
        failed = [g for g in view["gates"] if not g["ok"]]
        if failed:
            raise Refused(" ".join(f"{g['name']}: {g['text']}" for g in failed))
        return dbt_project.build(self, self.definition(answers), answers)

    def check(self, sql: str, answers: dict[str, str]) -> dict:
        settled = self._query("definition", answers)
        with within(SECONDS):
            mine = align(self.read(sql), settled)
            found = self._explained(settled, mine)
            ours, theirs = self.engine.measure(settled).plans, self.engine.measure(mine).plans
            level = ours.keys() == theirs.keys() and all(abs(ours[p] - v) < 0.005 for p, v in theirs.items())
            return {"same": not found["steps"], "same_numbers": level, "bridge": {"left": "Settled definition", "right": "Your report", **found},
                    "repeats": sum(r.rows for r in self.engine.repeats(mine))}

    def read(self, sql: str) -> Query:
        """Parses a report from outside and proves the reading: its own text must give the same numbers."""
        q = sqlmodel.parse(sql, self.engine)
        ours, theirs = self.engine.measure(q).plans, self.engine.as_written(sql)
        if ours.keys() != theirs.keys() or any(abs(ours[p] - v) > 1e-6 * max(1, abs(v)) for p, v in theirs.items()):
            raise Unsupported("This desk cannot read the query correctly: run as written, it gives other numbers. "
                              "Samples, random values and renamed table columns cause this.")
        return q


class Refused(Exception):
    pass


def _lower(text: str | None) -> str:
    return "another rule" if text is None else text[0].lower() + text[1:]


def _adding_up(shares: list[float], whole: float) -> list[float]:
    """Rounds to hundredths so that the rounded shares still add up: the largest remainders get the rest."""
    down = [int(s * 100 // 1) for s in shares]
    missing = round(whole * 100) - sum(down)
    order = sorted(range(len(shares)), key=lambda i: down[i] - shares[i] * 100)
    for i in range(abs(missing)) if shares else ():
        down[order[i % len(order)]] += 1 if missing > 0 else -1
    return [d / 100 for d in down]
