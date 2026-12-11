"""Agent harness: tool registry, planner, step budget, an isolated subagent, and trace compaction."""

import re
import time
from dataclasses import dataclass, field

from . import metrics, sqltool
from .artifacts import compose, fmt
from .claims import check, parse_deck
from .ingest import Room, ingest

STEP_BUDGET = 24


@dataclass
class Tool:
    name: str
    doc: str
    params: dict
    fn: object


@dataclass
class Trace:
    steps: list = field(default_factory=list)
    budget: int = STEP_BUDGET

    def add(self, tool: str, args: dict, summary: str, ok: bool = True, sub: list | None = None) -> None:
        if len(self.steps) >= self.budget:
            raise RuntimeError("step budget exhausted")
        self.steps.append({"n": len(self.steps) + 1, "tool": tool, "args": args, "ok": ok,
                           "summary": summary, "sub": sub or []})

    def chars(self) -> int:
        return sum(len(str(s)) for s in self.steps)


class Session:
    def __init__(self, files: dict, cfg=None):
        self.files = files
        self.room: Room = ingest(files, cfg) if cfg else ingest(files)
        self.arts = metrics.compute_all(self.room)
        self.tools = self._tools()

    def _tools(self) -> dict[str, Tool]:
        t = [
            Tool("list_files", "List the files in the data room", {}, self.t_list),
            Tool("inspect_schema", "Inferred column mapping and quarantined rows of one file",
                 {"file": "string"}, self.t_inspect),
            Tool("metric", "Compute one named metric with formula and sources", {"name": "string"}, self.t_metric),
            Tool("check_claim", "Verdict for one management claim", {"claim": "string"}, self.t_claim),
            Tool("sql", "SELECT over the normalized tables", {"query": "string"}, self.t_sql),
            Tool("compose", "Arithmetic over computed metric ids", {"expr": "string"}, self.t_compose),
            Tool("reconcile", "Subagent: reconcile billing revenue to the P&L in its own context", {}, self.t_reconcile),
        ]
        return {x.name: x for x in t}

    def catalog(self) -> list[dict]:
        return [{"name": t.name, "doc": t.doc, "params": t.params} for t in self.tools.values()]

    def t_list(self):
        return {"files": [{"name": n, "bytes": len(b)} for n, b in self.files.items()]}, f"{len(self.files)} files"

    def t_inspect(self, file: str):
        rep = self.room.reports.get(file)
        if rep is None:
            raise KeyError(f"no such file '{file}'")
        return {"file": file}, f"{rep.role}: {rep.rows_ok}/{rep.rows_in} rows read, {len(rep.quarantined)} set aside"

    def t_metric(self, name: str):
        if name not in metrics.METRICS:
            raise KeyError(f"unknown metric '{name}'")
        a = self.arts.get(name)
        if a is None:
            raise KeyError(f"'{name}' cannot be computed from this room")
        return a.public(), f"{a.label} = {fmt(a.value, a.unit)}"

    def t_claim(self, claim: str):
        res = {c["id"]: c for c in check(parse_deck(self.room.deck), self.room, self.files)}
        if claim not in res:
            raise KeyError(f"no claim '{claim}'")
        c = res[claim]
        return c, f"{c['verdict']}: {c['text']}"

    def t_sql(self, query: str):
        r = sqltool.run(self.room, query)
        return r, f"{len(r['rows'])} row(s)"

    def t_compose(self, expr: str):
        r = compose(expr, self.arts)
        return r, f"{r['expr']} = {r['shown']}"

    def t_reconcile(self):
        sub = Trace(budget=6)
        data = metrics.revenue_check(self.room)
        sub.add("read_billing", {}, f"{len(self.room.billing)} billing rows")
        sub.add("read_pnl", {}, f"{len([r for r in self.room.pnl if r['line'].lower() == 'revenue'])} revenue cells")
        worst = max(data["quarters"], key=lambda q: abs(q["gap_pct"] or 0))
        sub.add("compare", {}, f"largest gap {worst['quarter']}: billing {fmt(worst['billing'], 'usd')} vs P&L {fmt(worst['pnl'], 'usd')}")
        ok = data["max_gap_pct"] < 0.01
        verdict = ("billing reconciles to the P&L within 1% in every quarter" if ok else "billing does not reconcile")
        return {"result": data, "sub": sub.steps, "verdict": verdict}, verdict

    def call(self, trace: Trace, tool: str, args: dict) -> dict | None:
        if tool not in self.tools:
            trace.add(tool, args, "unknown tool, call rejected", ok=False)
            return None
        t0 = time.perf_counter()
        try:
            out, summary = self.tools[tool].fn(**args)
        except (KeyError, TypeError, ValueError, sqltool.SqlRejected) as e:
            trace.add(tool, args, f"rejected: {e}", ok=False)
            return None
        sub = out.get("sub") if isinstance(out, dict) else None
        trace.add(tool, args, summary, sub=sub)
        trace.steps[-1]["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        return out

    def run_diligence(self) -> dict:
        tr = Trace()
        self.call(tr, "list_files", {})
        for f in self.files:
            self.call(tr, "inspect_schema", {"file": f})
        claims = parse_deck(self.room.deck)
        needed = []
        for c in claims:
            if c["metric"] in metrics.METRICS and c["metric"] not in needed:
                needed.append(c["metric"])
        for m in needed:
            self.call(tr, "metric", {"name": m})
        self.call(tr, "reconcile", {})
        results = []
        for c in claims:
            out = self.call(tr, "check_claim", {"claim": c["id"]})
            if out:
                results.append(out)
        return {"trace": tr.steps, "claims": results, "compaction": self.compact(tr, results)}

    def compact(self, tr: Trace, results: list[dict]) -> dict:
        ledger = []
        for c in results:
            comp = c["computed"]["shown"] if c.get("computed") else "n/a"
            ledger.append(f"{c['id']} {c['metric']}: deck says {c['text']!r}; computed {comp}; {c['verdict']}")
        before = tr.chars()
        after = sum(len(x) for x in ledger)
        return {"ledger": ledger, "chars_before": before, "chars_after": after,
                "note": "The summary writer sees only the ledger, never the raw trace."}

    def answer(self, question: str, call: dict | None) -> dict:
        """Run one planned tool call. `call` comes from the model planner or the rule router."""
        tr = Trace(budget=4)
        if not call or call.get("tool") in (None, "none"):
            tr.add("none", {}, "the data room does not contain what this question needs", ok=False)
            return {"trace": tr.steps, "answer": None, "abstained": True}
        out = self.call(tr, call["tool"], call.get("args", {}))
        return {"trace": tr.steps, "answer": out, "abstained": out is None}


ROUTES = [
    (("segment",), {"tool": "sql", "args": {"query": (
        "SELECT segment, SUM(mrr) AS mrr FROM billing WHERE month='2025-12' GROUP BY segment ORDER BY mrr DESC")}}),
    (("net revenue retention", "nrr"), {"tool": "metric", "args": {"name": "nrr_2025"}}),
    (("gross revenue retention", "grr"), {"tool": "metric", "args": {"name": "grr_2025"}}),
    (("largest customer", "concentration"), {"tool": "metric", "args": {"name": "top_customer_share"}}),
    (("logo",), {"tool": "metric", "args": {"name": "logo_retention"}}),
    (("gross margin",), {"tool": "metric", "args": {"name": "gross_margin_2025"}}),
    (("arr",), {"tool": "metric", "args": {"name": "arr_2025"}}),
]


def rule_route(question: str) -> dict:
    q = question.lower()
    for words, call in ROUTES:
        if any(re.search(rf"\b{w}\b", q) for w in words):
            return call
    return {"tool": "none", "args": {}}
