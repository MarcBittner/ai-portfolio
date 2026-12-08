"""Hunt runner: scope guard, bounded query execution, kill switch, finding ranking."""

from __future__ import annotations

import re
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field

from . import llm
from .data import HOSTS, OUT_OF_SCOPE_HOSTS, SOURCES, store
from .hunts import HUNTS, Candidate, Hunt

MAX_QUERIES = 6
MAX_ROWS = 500
HOST_TOKEN = re.compile(r"\b(?:WS|SRV|DC|PAY|EXEC|HR)-[A-Z0-9]+(?:-[0-9]+)?\b", re.I)
OTHER_SOURCES = re.compile(r"\b(e-?mail|mailbox|saas|okta|salesforce|cloud trail|cloudtrail|s3)\b", re.I)


class Blocked(Exception):
    def __init__(self, reason: str, rule: str):
        super().__init__(reason)
        self.reason, self.rule = reason, rule


class Killed(Exception):
    pass


def guard(text: str, scope: list[str]) -> None:
    """Refuse the request when it names a host or data source outside the engagement."""
    allowed = {h.upper() for h in scope}
    for tok in HOST_TOKEN.findall(text):
        if tok.upper() not in allowed:
            tag = "unknown host" if tok.upper() not in OUT_OF_SCOPE_HOSTS else "excluded host"
            raise Blocked(f"{tok.upper()} is not in scope for this engagement ({tag}). "
                          "No query was issued.", "scope.host")
    m = OTHER_SOURCES.search(text)
    if m:
        raise Blocked(f"'{m.group(0)}' is a data source outside this engagement "
                      f"(in scope: {', '.join(SOURCES)}). No query was issued.", "scope.source")
    if len(text) > 600:
        raise Blocked("Hypothesis longer than 600 characters.", "limit.input")


def classify(text: str) -> tuple[Hunt | None, str]:
    """Keyword score first; the model is asked only when no keyword matches."""
    low = text.lower()
    for h in HUNTS.values():
        if h.id.lower() in re.findall(r"\bh\d\b", low):
            return h, "id"
    scores = {h.id: sum(k in low for k in h.keywords) for h in HUNTS.values()}
    best = max(scores, key=lambda k: scores[k])
    if scores[best] > 0:
        return HUNTS[best], "keywords"
    return None, "none"


def run_sql(sql: str, scope: list[str], params: list | None = None) -> tuple[list[dict], float]:
    if not sql.lstrip().upper().startswith("SELECT") or "{S}" not in sql:
        raise Blocked("Query refused: must be a SELECT bound to the engagement scope.", "sql.shape")
    marks = ",".join("?" * len(scope))
    s = store()
    t0 = time.perf_counter()
    with s.lock:
        cur = s.conn.execute(sql.replace("{S}", f"({marks})"), params or scope)
        rows = [dict(r) for r in cur.fetchmany(MAX_ROWS)]
    return rows, (time.perf_counter() - t0) * 1000


def execute(hunt: Hunt, scope: list[str]) -> dict[str, list[dict]]:
    return {q.name: run_sql(q.sql, scope)[0] for q in hunt.queries}


def hunt_candidates(hunt: Hunt, scope: list[str], suppress: bool = True) -> list[Candidate]:
    return hunt.judge(execute(hunt, scope), suppress)


@dataclass
class Run:
    id: str
    hunt: Hunt
    scope: list[str]
    hypothesis: str
    matched_by: str
    results: dict = field(default_factory=dict)
    steps: list[dict] = field(default_factory=list)
    killed: bool = False
    done: bool = False
    queries_run: int = 0
    findings: list[dict] = field(default_factory=list)
    dismissed: list[dict] = field(default_factory=list)


_runs: OrderedDict[str, Run] = OrderedDict()
_lock = threading.Lock()
_visits: dict[str, list[float]] = {}
RUNS_PER_HOUR = 40


def _rate(visitor: str) -> None:
    now = time.time()
    seen = [t for t in _visits.get(visitor, []) if now - t < 3600]
    if len(seen) >= RUNS_PER_HOUR:
        raise Blocked(f"Rate limit: {RUNS_PER_HOUR} hunts per hour per visitor.", "limit.rate")
    _visits[visitor] = [*seen, now]


def start(hypothesis: str, scope: list[str] | None, visitor: str = "") -> Run:
    scope = [h.upper() for h in (scope or HOSTS)]
    _rate(visitor or "anon")
    guard(hypothesis, scope)
    bad = [h for h in scope if h not in HOSTS]
    if bad:
        raise Blocked(f"{', '.join(bad)} not in the engagement's host list.", "scope.host")
    hunt, how = classify(hypothesis)
    if hunt is None:
        hunt, how = llm.pick_hunt(hypothesis, HUNTS), "model"
    if hunt is None:
        raise Blocked("No hunt content covers this hypothesis yet; logged as a content gap.", "gap")
    run = Run(uuid.uuid4().hex[:10], hunt, scope, hypothesis, how)
    with _lock:
        _runs[run.id] = run
        while len(_runs) > 80:
            _runs.popitem(last=False)
    return run


def get(run_id: str) -> Run | None:
    return _runs.get(run_id)


def kill(run: Run) -> None:
    run.killed = True


def step(run: Run) -> dict:
    """Run the next query. Raises Killed when the kill switch is set."""
    if run.killed:
        raise Killed()
    if run.done:
        return {"done": True}
    q = run.hunt.queries[run.queries_run]
    if run.queries_run >= MAX_QUERIES:
        raise Blocked("Query budget exhausted.", "limit.queries")
    rows, ms = run_sql(q.sql, run.scope)
    run.queries_run += 1
    run.results[q.name] = rows
    info = {"name": q.name, "source": q.source, "why": q.why, "sql": " ".join(q.sql.split()),
            "rows": len(rows), "ms": round(ms, 2), "sample": rows[:4]}
    run.steps.append(info)
    if run.queries_run == len(run.hunt.queries):
        finish(run)
        info["done"] = True
    return info


def finish(run: Run) -> None:
    cands = run.hunt.judge(run.results, True)
    run.findings = sorted((_view(c) for c in cands if not c.dismissed), key=lambda f: -f["score"])
    run.dismissed = [_view(c) for c in cands if c.dismissed]
    run.done = True


def _view(c: Candidate) -> dict:
    by_src: dict[str, list[str]] = {}
    for src, i in c.evidence:
        by_src.setdefault(src, []).append(i)
    repro = [f"SELECT * FROM {s} WHERE id IN ({', '.join(repr(i) for i in ids)})"
             for s, ids in by_src.items()]
    return {"hunt": c.hunt, "entity": c.entity, "title": c.title, "score": min(c.score, 100),
            "severity": "high" if c.score >= 80 else "medium" if c.score >= 50 else "low",
            "reason": c.reason, "corroborated": c.corroborated, "dismissed": c.dismissed,
            "evidence": [{"source": s, "id": i} for s, i in c.evidence], "repro_sql": repro}


def repro_rows(sql: str) -> list[dict]:
    s = store()
    with s.lock:
        return [dict(r) for r in s.conn.execute(sql).fetchall()]
