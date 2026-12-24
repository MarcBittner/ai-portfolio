"""Turns a drilled board into what the page shows."""

from __future__ import annotations

from dataclasses import asdict

from .desk import Board, Row, headline, named, note
from .model import GATES
from .plan import LABEL
from .verdict import Cell, RouteVerdict

WHY = {
    "tool": "it always passes",
    "or": "its failure is ignored",
    "pipe": "pipe hides the result",
    "next": "the script goes on",
    "job_continue": "the job may fail",
    "step_continue": "the step may fail",
    "condition": "deploy ignores red",
    "not_waited": "deploy does not wait",
    "manual_optional": "nobody has to click",
    "setting": "nobody is asked",
    "catch": "the failure is caught",
    "return_status": "the exit code is dropped",
    "too_late": "it runs after the deploy",
    "if": "the script goes on",
    "negated": "the result is turned round",
    "substitution": "the result is hidden",
    "background": "nobody waits for it",
}


def board(found: Board) -> dict:
    plan = found.plan
    return {
        "headline": headline(found),
        "gates": GATES,
        "rows": [_row(r, found) for r in found.rows],
        "advice": [{**asdict(a), "title": GATES[a.gate]} for a in plan.gates],
        "exact": plan.exact,
        "work": [
            {"who": p.who, "knows": [LABEL[s] for s in p.knows], "hours": p.hours,
             "changes": [_change(c) for c, who in plan.work.items() if who == p.who]}
            for p in found.estate.team
        ],
        "left": [_change(c) for c in plan.left],
        "note": note(found),
    }  # fmt: skip


def _change(change) -> dict:
    return {"pipeline": change.pipeline, "gate": change.gates[0], "gates": named(change), "hours": change.hours,
            "kind": change.kind, "releases": change.releases}  # fmt: skip


def _row(row: Row, found: Board) -> dict:
    facts = found.estate.facts(row.name)
    return {
        "name": row.name,
        "system": LABEL.get(row.system or "", "not read"),
        "team": facts.team,
        "releases": facts.releases_a_week,
        "listed": row.name in found.estate.pipelines,
        "error": row.error,
        "error_line": row.error_line,
        "cells": {gate: cell(c, row.proposals.get(gate)) for gate, c in row.cells.items()},
    }


def cell(found: Cell, proposal=None) -> dict:
    worst = found.worst
    short = ""
    if found.status == "leaks" and worst and worst.loss:
        short = WHY.get(worst.loss.kind, "")
        if worst.loss.kind == "setting" and worst.control and worst.control.fix:
            short = "silence counts as yes"
    elif found.status == "skipped" and worst:
        short = f"on {worst.route.label.removeprefix('push to ').removeprefix('manual run, ')}"
    elif found.status == "holds" and worst and worst.control:
        short = worst.control.tool.removeprefix("environment ").removeprefix("manual job ")
    return {
        "status": found.status,
        "short": short,
        "routes": [_route(r) for r in sorted(found.routes, key=lambda r: r is not worst)],
        "notes": [{"line": line, "text": text} for line, text in found.notes],
        "fix": {"kind": proposal.kind, "edits": proposal.edits, "reason": proposal.reason, "environment": proposal.environment}
        if proposal
        else None,
    }


def _route(found: RouteVerdict) -> dict:
    return {
        "label": found.route.label,
        "status": found.status,
        "hops": [asdict(h) for h in found.hops],
        "doubts": [{"line": line, "text": text} for line, text in found.doubts],
    }
