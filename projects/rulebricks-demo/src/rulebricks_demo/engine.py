"""Decision table engine.

A row is structured data (tier, region, promo sets and a total range). It compiles to an
expression string that a whitelisted AST evaluator turns into a closure: no eval, no calls,
no attribute access. First matching row wins; the table check reports any input matched by
two rows (overlap) or by none (gap).
"""

from __future__ import annotations

import ast
import json
import operator
import random
import time
from collections.abc import Callable
from functools import lru_cache
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

TIERS = ("bronze", "silver", "gold", "platinum")
REGIONS = ("west", "east", "central", "intl")
PROMOS = ("none", "SPRING10", "VIP")
DOMAINS: dict[str, tuple[str, ...]] = {"tier": TIERS, "region": REGIONS, "promo": PROMOS}
VARS = frozenset({"tier", "region", "promo", "total"})
MAX_EXPR = 600


class ExprError(ValueError):
    pass


_CMP: dict[type, Callable[[Any, Any], bool]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}

Env = dict[str, Any]


def _build(node: ast.AST) -> Callable[[Env], Any]:
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float | str | bool):
        value = node.value
        return lambda env: value
    if isinstance(node, ast.Name) and node.id in VARS:
        name = node.id
        return lambda env: env[name]
    if isinstance(node, ast.Tuple | ast.List):
        items = [_build(e) for e in node.elts]
        return lambda env: tuple(i(env) for i in items)
    if isinstance(node, ast.BoolOp):
        parts = [_build(v) for v in node.values]
        if isinstance(node.op, ast.And):
            return lambda env: all(p(env) for p in parts)
        return lambda env: any(p(env) for p in parts)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = _build(node.operand)
        return lambda env: not inner(env)
    if isinstance(node, ast.Compare) and all(type(o) in _CMP for o in node.ops):
        left = _build(node.left)
        rights = [_build(c) for c in node.comparators]
        ops = [_CMP[type(o)] for o in node.ops]

        def compare(env: Env) -> bool:
            lhs = left(env)
            for op, right in zip(ops, rights, strict=True):
                rhs = right(env)
                if not op(lhs, rhs):
                    return False
                lhs = rhs
            return True

        return compare
    raise ExprError(f"unsupported expression element: {type(node).__name__}")


@lru_cache(maxsize=2048)
def compile_expr(src: str) -> Callable[[Env], Any]:
    if len(src) > MAX_EXPR:
        raise ExprError("expression too long")
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as exc:
        raise ExprError(f"cannot parse {src!r}") from exc
    return _build(tree.body)


def _ordered(vals: list[str], domain: tuple[str, ...]) -> list[str]:
    return [d for d in domain if d in set(vals)]


class Row(BaseModel):
    id: str
    name: str
    tier: list[str]
    region: list[str]
    promo: list[str]
    total_min: float = Field(default=0, ge=0)
    total_max: float | None = None
    discount: int = Field(ge=0, le=50)
    approval: bool = False

    @field_validator("tier", "region", "promo")
    @classmethod
    def _nonempty(cls, v: list[str], info: Any) -> list[str]:
        domain = DOMAINS[info.field_name]
        bad = [x for x in v if x not in domain]
        if bad:
            raise ValueError(f"unknown {info.field_name}: {bad}")
        out = _ordered(v, domain)
        if not out:
            raise ValueError(f"{info.field_name} needs at least one value")
        return out

    @model_validator(mode="after")
    def _range(self) -> Row:
        if self.total_max is not None and self.total_max <= self.total_min:
            raise ValueError("total_max must be greater than total_min")
        return self


def _clause(name: str, vals: list[str], domain: tuple[str, ...]) -> str | None:
    if len(vals) == len(domain):
        return None
    if len(vals) == 1:
        return f"{name} == {json.dumps(vals[0])}"
    return f"{name} in ({', '.join(json.dumps(v) for v in vals)})"


def row_expr(row: Row) -> str:
    parts = [
        _clause("tier", row.tier, TIERS),
        _clause("region", row.region, REGIONS),
        _clause("promo", row.promo, PROMOS),
    ]
    clauses = [p for p in parts if p]
    if row.total_min > 0:
        clauses.append(f"total >= {row.total_min:g}")
    if row.total_max is not None:
        clauses.append(f"total < {row.total_max:g}")
    return " and ".join(clauses) or "True"


def matcher(row: Row) -> Callable[[Env], Any]:
    return compile_expr(row_expr(row))


class Outcome(BaseModel):
    discount_pct: int
    approval_required: bool
    matched_row: str | None
    matched_n: int | None


NO_MATCH = Outcome(discount_pct=0, approval_required=False, matched_row=None, matched_n=None)


def evaluate(rows: list[Row], env: Env) -> tuple[Outcome, list[dict[str, Any]]]:
    trace: list[dict[str, Any]] = []
    for n, row in enumerate(rows, 1):
        hit = bool(matcher(row)(env))
        trace.append({"n": n, "id": row.id, "hit": hit})
        if hit:
            return (
                Outcome(
                    discount_pct=row.discount,
                    approval_required=row.approval,
                    matched_row=row.id,
                    matched_n=n,
                ),
                trace,
            )
    return NO_MATCH, trace


def timed_evaluate(rows: list[Row], env: Env) -> tuple[Outcome, list[dict[str, Any]], float]:
    t0 = time.perf_counter()
    outcome, trace = evaluate(rows, env)
    return outcome, trace, (time.perf_counter() - t0) * 1000


def analyze(rows: list[Row]) -> dict[str, Any]:
    cuts = {0.0}
    for r in rows:
        cuts.add(float(r.total_min))
        if r.total_max is not None:
            cuts.add(float(r.total_max))
    overlaps: dict[tuple[int, ...], dict[str, Any]] = {}
    gap_cells = 0
    gap_example: dict[str, Any] | None = None
    fns = [matcher(r) for r in rows]
    for total in sorted(cuts):
        for tier in TIERS:
            for region in REGIONS:
                for promo in PROMOS:
                    env = {"tier": tier, "region": region, "promo": promo, "total": total}
                    hits = tuple(n for n, f in enumerate(fns, 1) if f(env))
                    if len(hits) > 1:
                        slot = overlaps.setdefault(hits, {"rows": list(hits), "cells": 0})
                        slot["cells"] += 1
                        slot.setdefault("example", env)
                    elif not hits:
                        gap_cells += 1
                        gap_example = gap_example or env
    return {
        "overlaps": list(overlaps.values()),
        "gaps": {"cells": gap_cells, "example": gap_example},
        "clean": not overlaps and gap_cells == 0,
        "issue_cells": gap_cells + sum(o["cells"] for o in overlaps.values()),
    }


def _gen_orders(n: int = 5000) -> tuple[dict[str, Any], ...]:
    rng = random.Random(20261215)
    out = []
    for i in range(1, n + 1):
        tier = rng.choices(TIERS, weights=[45, 30, 17, 8])[0]
        region = rng.choices(REGIONS, weights=[30, 30, 25, 15])[0]
        promo = rng.choices(PROMOS, weights=[70, 20, 10])[0]
        total = round(min(4000.0, max(15.0, rng.lognormvariate(5.2, 0.9))), 2)
        out.append(
            {"id": f"RO-{i:05d}", "tier": tier, "region": region, "promo": promo, "total": total}
        )
    return tuple(out)


ORDERS = _gen_orders()


def _net(order: dict[str, Any], outcome: Outcome) -> float:
    return order["total"] * (1 - outcome.discount_pct / 100)


def backtest(base: list[Row], candidate: list[Row], limit: int = 100) -> dict[str, Any]:
    t0 = time.perf_counter()
    base_fns = [(r, matcher(r)) for r in base]
    cand_fns = [(r, matcher(r)) for r in candidate]

    def run(fns: list[tuple[Row, Callable[[Env], Any]]], order: dict[str, Any]) -> Outcome:
        for n, (row, fn) in enumerate(fns, 1):
            if fn(order):
                return Outcome(
                    discount_pct=row.discount,
                    approval_required=row.approval,
                    matched_row=row.id,
                    matched_n=n,
                )
        return NO_MATCH

    base_rev = cand_rev = 0.0
    flipped: list[dict[str, Any]] = []
    by_row: dict[str, dict[str, Any]] = {}
    for order in ORDERS:
        before = run(base_fns, order)
        after = run(cand_fns, order)
        b, a = _net(order, before), _net(order, after)
        base_rev += b
        cand_rev += a
        if (before.discount_pct, before.approval_required) != (
            after.discount_pct,
            after.approval_required,
        ):
            delta = round(a - b, 2)
            flipped.append(
                {
                    **order,
                    "before": before.model_dump(),
                    "after": after.model_dump(),
                    "delta": delta,
                }
            )
            key = after.matched_row or "none"
            slot = by_row.setdefault(key, {"row": key, "n": after.matched_n, "count": 0, "delta": 0})
            slot["count"] += 1
            slot["delta"] = round(slot["delta"] + delta, 2)
    flipped.sort(key=lambda f: (-abs(f["delta"]), f["id"]))
    return {
        "orders": len(ORDERS),
        "flipped": len(flipped),
        "base_revenue": round(base_rev, 2),
        "candidate_revenue": round(cand_rev, 2),
        "revenue_delta": round(cand_rev - base_rev, 2),
        "flipped_orders": flipped[:limit],
        "by_row": sorted(by_row.values(), key=lambda s: -s["count"]),
        "eval_ms": round((time.perf_counter() - t0) * 1000, 1),
    }


_FIELDS = ("name", "tier", "region", "promo", "total_min", "total_max", "discount", "approval")


def diff(a: list[Row], b: list[Row]) -> dict[str, Any]:
    ai = {r.id: (n, r) for n, r in enumerate(a, 1)}
    bi = {r.id: (n, r) for n, r in enumerate(b, 1)}
    changed = []
    for rid, (n, row) in bi.items():
        if rid not in ai:
            continue
        before = ai[rid][1]
        fields = {
            f: {"before": getattr(before, f), "after": getattr(row, f)}
            for f in _FIELDS
            if getattr(before, f) != getattr(row, f)
        }
        if fields:
            changed.append({"id": rid, "n": n, "name": row.name, "fields": fields})
    return {
        "changed": changed,
        "added": [{"id": rid, "n": n, "name": r.name} for rid, (n, r) in bi.items() if rid not in ai],
        "removed": [
            {"id": rid, "n": n, "name": r.name} for rid, (n, r) in ai.items() if rid not in bi
        ],
    }
