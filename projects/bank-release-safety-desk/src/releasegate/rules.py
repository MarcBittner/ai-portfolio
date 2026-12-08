"""Release-safety checks. Each has a check, a default fix and a reason."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

SLO_PCT = 99.95
WINDOW_MIN = 30 * 24 * 60
BUDGET_MIN = round(WINDOW_MIN * (100 - SLO_PCT) / 100, 2)
LOW_BUDGET_FRACTION = 0.25
COST_REVIEW_USD = 400
WEIGHT = {"block": 10, "warn": 4}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    meaning: str
    check: Callable[[dict, dict], dict | None]
    fix: Callable[[dict], dict] | None
    fix_text: str


def in_blackout(s: dict) -> str | None:
    if s["month_end"]:
        return "month end"
    if s["day"] in ("sat", "sun"):
        return "weekend"
    if s["day"] == "fri" and (s["hour"] or 0) >= 15:
        return "Friday afternoon"
    return None


def remaining_budget(ctx: dict) -> float:
    return round(BUDGET_MIN - ctx["budget_used"], 2)


def _chk_migration(s, c):
    if s["destructive"]:
        return {"destructive_migration": True, "rows": s["rows"]}


def _chk_scope(s, c):
    if s["scope"] in ("all", "unstated"):
        return {"scope": s["scope"], "tenants": s["tenants"], "migration": s["migration"]}


def _chk_window(s, c):
    why = in_blackout(s)
    if why:
        return {"window": why, "day": s["day"], "hour": s["hour"]}


def _chk_rollback(s, c):
    if s["rollback"] != "tested" and (s["migration"] or s["rollback"] is None):
        return {"rollback": s["rollback"], "migration": s["migration"]}


def _chk_iam(s, c):
    if s["iam_wide"]:
        return {"wildcard_iam": True}


def _chk_rehearsal(s, c):
    if s["migration"] and s["rows"] and (s["test_rows"] or 0) * 100 < s["rows"]:
        return {"rows": s["rows"], "tested_rows": s["test_rows"] or 0}


def _chk_budget(s, c):
    left = remaining_budget(c)
    if left <= 0:
        return {"budget_min": BUDGET_MIN, "used_min": c["budget_used"], "state": "exhausted"}


def _chk_budget_low(s, c):
    left = remaining_budget(c)
    if 0 < left < BUDGET_MIN * LOW_BUDGET_FRACTION:
        return {"budget_min": BUDGET_MIN, "remaining_min": left, "state": "low"}


def _chk_cost(s, c):
    if s["cost_delta"] > COST_REVIEW_USD and not s["cost_tagged"]:
        return {"monthly_usd": s["cost_delta"], "review_over_usd": COST_REVIEW_USD}


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("CH-001", "Migration breaks the running version", "block",
         "Adding a NOT NULL column or dropping an index in one step means the old and new code cannot run together, so a rollback cannot work.",
         _chk_migration, lambda s: {"destructive": False, "expand_contract": True},
         "split it into expand and contract releases: add the column nullable, backfill, switch, drop later"),
    Rule("CH-002", "Reaches every bank at once", "block",
         "One bad release then hits every customer's account opening at the same time.",
         _chk_scope, lambda s: {"scope": "rings"}, "roll out by tenant ring: one pilot bank first, then wider"),
    Rule("CH-003", "Planned inside a change blackout", "block",
         "Releases at month end, on weekends or on Friday afternoon land when the fewest people can respond.",
         _chk_window, lambda s: {"day": "tue", "hour": 10, "month_end": False}, "move it to Tuesday 10:00 Pacific"),
    Rule("CH-004", "Rollback is not proven", "block",
         "A rollback nobody has rehearsed is a guess; for a data change it may not exist.",
         _chk_rollback, lambda s: {"rollback": "tested"}, "rehearse the rollback in staging and record it"),
    Rule("CH-005", "Wildcard IAM permission", "block",
         "A role with iam:* can grant itself anything, which no audit accepts.",
         _chk_iam, lambda s: {"iam_wide": False}, "replace it with the specific actions the service uses"),
    Rule("CH-006", "Migration rehearsed on far too little data", "warn",
         "Lock times and plan changes only show up at production size.",
         _chk_rehearsal, lambda s: {"test_rows": s["rows"]}, "rehearse on a production-size restore"),
    Rule("CH-007", "Error budget is spent: change freeze", "block",
         "Once the month's allowed downtime is used, only fixes for reliability may ship.",
         _chk_budget, None, "no default: wait for the window to recover or record an exception with the on-call lead"),
    Rule("CH-008", "Error budget is low", "warn",
         "Little allowed downtime is left, so the rollout is slowed and a person must watch it.",
         _chk_budget_low, None, "the plan doubles every bake time and adds a human checkpoint"),
    Rule("CH-009", "Adds spend above the review line", "warn",
         "Capacity added without a cost owner turns into an unowned bill.",
         _chk_cost, lambda s: {"cost_tagged": True}, "tag the new capacity with a cost owner and review it at the monthly cost meeting"),
]}


def evaluate(spec: dict, ctx: dict) -> list[dict]:
    out = []
    for r in RULES.values():
        facts = r.check(spec, ctx)
        if facts is not None:
            out.append({"rule_id": r.id, "title": r.title, "severity": r.severity, "facts": facts,
                        "priority": WEIGHT[r.severity] + (3 if spec["migration"] else 0),
                        "fix_text": r.fix_text, "fixable": r.fix is not None})
    out.sort(key=lambda f: (-f["priority"], f["rule_id"]))
    return out


def apply_fix(spec: dict, rule_id: str) -> dict:
    new = copy.deepcopy(spec)
    fix = RULES[rule_id].fix
    if fix is None:
        return new
    new.update(fix(spec))
    return new


def apply_all(spec: dict, ctx: dict) -> dict:
    for f in evaluate(spec, ctx):
        spec = apply_fix(spec, f["rule_id"])
    return spec
