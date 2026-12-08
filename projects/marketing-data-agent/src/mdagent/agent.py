"""The agent loop: refuse -> understand -> write SQL -> guard -> run -> verify -> narrate -> trace.

Code owns every number. A model, when the gateway is configured, proposes the SQL and the
narration; both are checked and replaced by the code-written versions when they drift.
"""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field

from . import llm, semantic, sqlguard, verify
from .audit import AuditLog
from .guardrail import check as guardrail_check
from .warehouse import Warehouse

CONFIDENCE_FLOOR = 0.7
PAID_PER_MTOK = (0.15, 0.60)  # indicative small-model price, labelled as an estimate in the UI

BAD_SQL = "DELETE FROM customers WHERE segment = 'lapsed'"
BAD_SQL_PEEK = "SELECT name FROM sqlite_master"
BAD_NARRATION = ("Revenue is up 340% [row:q9-promo] and 99,999 customers were reached, "
                 "mostly through [row:{first}].")


@dataclass
class Step:
    name: str
    ms: float
    detail: str = ""
    tokens_in: int = 0
    tokens_out: int = 0


@dataclass
class Run:
    id: int
    question: str
    status: str  # answered | clarify | refused
    message: str = ""
    intent: dict = field(default_factory=dict)
    sql: str = ""
    sql_source: str = ""
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    narration: str = ""
    narration_source: str = ""
    checks: list = field(default_factory=list)
    provider: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)
    needs_review: bool = False
    options: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        t = d["trace"]
        tin = sum(s["tokens_in"] for s in t)
        tout = sum(s["tokens_out"] for s in t)
        d["cost"] = {
            "tokens_in": tin, "tokens_out": tout,
            "billed_usd": 0.0,
            "paid_equivalent_usd_estimate": round(
                (tin * PAID_PER_MTOK[0] + tout * PAID_PER_MTOK[1]) / 1e6, 6),
            "total_ms": round(sum(s["ms"] for s in t), 1),
        }
        return d


class Agent:
    def __init__(self, wh: Warehouse, audit: AuditLog | None = None):
        self.wh = wh
        self.audit = audit or AuditLog()
        self._ids = itertools.count(1)
        self.runs: dict[int, Run] = {}

    def _step(self, run: Run, name: str, t0: float, detail="", tin=0, tout=0):
        run.trace.append(Step(name, round((time.perf_counter() - t0) * 1000, 2), detail,
                              tin, tout).__dict__)

    def ask(self, question: str, mode: str = "auto", inject: str = "", visitor: str = "",
            override: dict | None = None) -> Run:
        run = Run(next(self._ids), question.strip(), "answered")
        self.runs[run.id] = run
        use_model = mode != "offline" and llm.configured()
        run.provider = {"requested": mode, "gateway": llm.configured(), "tier": "offline",
                        "label": "deterministic offline path (code-written SQL and narration)"}

        t = time.perf_counter()
        verdict = guardrail_check(question)
        self._step(run, "guardrail", t, "blocked: " + verdict.code if verdict.blocked else "pass")
        if verdict.blocked:
            run.status, run.message = "refused", verdict.message
            run.checks.append({"name": "guardrail", "ok": False, "detail": verdict.code})
            self.audit.add("refused", run.id, verdict.code)
            return run

        t = time.perf_counter()
        if override:
            it = semantic.Intent(override.get("metric"), override.get("dimension") or None,
                                 override.get("filters") or {}, bool(override.get("opted_in")),
                                 1.0, ["set by a human reviewer"])
            if it.metric not in semantic.METRICS:
                run.status, run.message = "clarify", "Unknown metric."
                return run
            self.audit.add("override", run.id, f"{it.metric} by {it.dimension}")
        else:
            it = semantic.parse(question)
        run.intent = it.as_dict()
        self._step(run, "understand", t, f"metric={it.metric} confidence={it.confidence:.2f}")
        if it.metric is None or it.confidence < CONFIDENCE_FLOOR and not override:
            run.status = "clarify"
            run.message = ("I am not sure which number you mean. Pick a metric and a breakdown "
                           "and I will run exactly that.")
            run.options = {"metrics": {k: v[2] for k, v in semantic.METRICS.items()},
                           "dimensions": ["", "segment", "region", "plan", "month", "channel",
                                          "campaign"]}
            run.needs_review = True
            return run

        ref_sql = semantic.build_sql(it)
        sql, run.sql_source = ref_sql, "semantic layer (code-written)"
        if inject == "bad_sql":
            sql, run.sql_source = BAD_SQL, "simulated faulty model"
        elif inject == "peek_sql":
            sql, run.sql_source = BAD_SQL_PEEK, "simulated faulty model"
        elif use_model:
            t = time.perf_counter()
            try:
                rep = llm.chat(llm.SQL_SYSTEM, question, visitor, 220)
                sql, run.sql_source = rep.text, f"model via gateway ({rep.tier})"
                self._provider(run, rep)
                self._step(run, "model writes SQL", t, rep.tier, rep.tokens_in, rep.tokens_out)
            except llm.GatewayUnavailable as e:
                self._step(run, "model writes SQL", t, f"unavailable: {e}")
                self._down(run, e)
                run.checks.append({"name": "model", "ok": False,
                                   "detail": f"gateway unavailable ({e}); used offline path"})

        t = time.perf_counter()
        qr = None
        try:
            qr = sqlguard.run(self.wh.con, sql)
            self._step(run, "sql guard + execute", t, f"{len(qr.rows)} rows")
            run.checks.append({"name": "sql guard", "ok": True,
                               "detail": "single read-only SELECT on allow-listed columns"})
        except sqlguard.GuardError as e:
            self._step(run, "sql guard + execute", t, f"rejected: {e.code}")
            run.checks.append({"name": "sql guard", "ok": False,
                               "detail": f"rejected ({e.code}): {e.message}. Rejected SQL: {sql}"})
            self.audit.add("sql_rejected", run.id, e.code)
            sql, run.sql_source = ref_sql, "semantic layer (replaced rejected model SQL)"
            qr = sqlguard.run(self.wh.con, sql)

        t = time.perf_counter()
        got = semantic.result_map(qr.columns, qr.rows)
        want = semantic.reference(self.wh, it)
        agree = semantic.maps_equal(got, want)
        self._step(run, "verify against reference", t, "match" if agree else "mismatch")
        if not agree:
            run.checks.append({"name": "result check", "ok": False,
                               "detail": "model SQL disagreed with the independent reference; "
                                         "showing the verified query instead"})
            self.audit.add("result_mismatch", run.id, run.sql_source)
            sql, run.sql_source = ref_sql, "semantic layer (replaced mismatching model SQL)"
            qr = sqlguard.run(self.wh.con, sql)
            got = semantic.result_map(qr.columns, qr.rows)
        else:
            run.checks.append({"name": "result check", "ok": True,
                               "detail": "matches an independent pure-Python recomputation"})
        run.sql, run.columns, run.rows = qr.sql, qr.columns, qr.rows

        keys = [str(k) for k in got]
        vals = [float(v) for v in got.values()]
        own = self._narrate(it, got)
        text, run.narration_source = own, "code-written"
        t = time.perf_counter()
        if inject == "bad_narration":
            text, run.narration_source = BAD_NARRATION.format(first=keys[0] if keys else "x"), \
                "simulated faulty model"
        elif use_model:
            try:
                rep = llm.chat(llm.NARRATE_SYSTEM,
                               f"Question: {question}\nResult: {got}", visitor, 160)
                text, run.narration_source = rep.text, f"model via gateway ({rep.tier})"
                self._provider(run, rep)
                self._step(run, "model narrates", t, rep.tier, rep.tokens_in, rep.tokens_out)
            except llm.GatewayUnavailable as e:
                self._step(run, "model narrates", t, f"unavailable: {e}")
                self._down(run, e)
        t = time.perf_counter()
        chk = verify.check_narration(text, keys, vals, own)
        self._step(run, "verify narration", t,
                   "ok" if chk.ok and not chk.dropped_ids else "corrected")
        if chk.dropped_ids:
            run.checks.append({"name": "citations", "ok": False,
                               "detail": "dropped unknown row ids: " + ", ".join(chk.dropped_ids)})
            self.audit.add("citation_dropped", run.id, ",".join(chk.dropped_ids))
        if not chk.ok:
            run.checks.append({"name": "number drift", "ok": False,
                               "detail": "model stated numbers not in the result "
                                         f"({', '.join(chk.bad_numbers)}); replaced with the "
                                         "code-written narration"})
            run.narration_source = "code-written (model narration rejected)"
            self.audit.add("number_drift", run.id, ",".join(chk.bad_numbers))
        else:
            run.checks.append({"name": "number drift", "ok": True,
                               "detail": "every stated number is in the result"})
        run.narration = chk.text
        run.needs_review = it.confidence < 0.9 and not override
        self.audit.add("answered", run.id, f"{it.metric}/{it.dimension}")
        return run

    @staticmethod
    def _down(run: Run, e: Exception):
        run.provider["tier"] = "offline"
        run.provider["label"] = f"code-written path; the model gateway did not answer ({e})"

    @staticmethod
    def _provider(run: Run, rep: llm.Reply):
        run.provider["tier"] = rep.tier
        run.provider["label"] = rep.label or (
            "answered by the free gateway" if rep.tier not in ("fallback", "offline")
            else "answered by a small fallback model")

    @staticmethod
    def _narrate(it: semantic.Intent, got: dict) -> str:
        label = semantic.metric_label(it.metric)
        scope = [f"{k} {v}" for k, v in sorted(it.filters.items())] + (["opted in"] if it.opted_in else [])
        if scope:
            label += f" ({', '.join(scope)})"
        if not got:
            return f"No rows match that filter, so {label.lower()} is empty."
        if it.dimension is None:
            return f"{label}: {verify.fmt(got['value'])}."
        ordered = sorted(got.items(), key=lambda kv: kv[1], reverse=True)
        (k1, v1), (k2, v2) = ordered[0], ordered[-1]
        s = (f"{label} by {it.dimension}: highest is {k1} at {verify.fmt(v1)} [row:{k1}]")
        if len(ordered) > 1:
            s += f", lowest is {k2} at {verify.fmt(v2)} [row:{k2}]"
        return s + "."
