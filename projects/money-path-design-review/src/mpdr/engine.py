"""Deterministic review of a proposed change to a money-moving backend.

Code scores options, finds engineering-quality gaps and builds the plan; no model is involved here.
"""

from __future__ import annotations

import math

AXES = ("speed", "scalability", "reliability", "cost", "maintainability")
DEFAULT_WEIGHTS = {"speed": 2, "scalability": 3, "reliability": 5, "cost": 2, "maintainability": 3}

PRACTICES = {
    "invariant_tests": "property tests that debits equal credits after any retry or replay",
    "contract_tests": "API contract tests between intake and ledger",
    "threat_model": "threat model for the posting path",
    "secrets_managed": "service credentials from a secret store with rotation",
    "slo_alerts": "SLO and alert on posting lag and reconciliation breaks",
    "tracing": "one trace id from intake to ledger entry",
    "rollback_plan": "cutover with dual writes and a tested rollback",
    "runbook": "runbook for a reconciliation break",
}

RULES = {
    "G-OPT-001": ("Chosen option fails a hard gate", 4, "pick an eligible option or change the target in writing", 2),
    "A-DEC-001": ("Chosen option is not the top-ranked", 1, "record why the ranking is overridden in the decision record", 1),
    "Q-TEST-001": ("No ledger invariant tests", 3, "add property tests for debit = credit across retries and replays", 4),
    "Q-TEST-002": ("No contract tests on the intake API", 2, "add consumer-driven contract tests", 2),
    "Q-SEC-001": ("No threat model for the posting path", 3, "write one and review it with security before launch", 3),
    "Q-SEC-002": ("Service credentials not managed", 2, "move credentials to a secret store with rotation", 2),
    "Q-OBS-001": ("No SLO or alert on posting lag", 3, "define the SLO and page on lag and reconciliation breaks", 3),
    "Q-OBS-002": ("No end-to-end trace", 2, "propagate one trace id from intake to ledger entry", 2),
    "Q-OPS-001": ("No tested rollback or dual-write cutover", 3, "dual-write behind a flag and rehearse the rollback", 4),
    "Q-OPS-002": ("No runbook for a reconciliation break", 2, "write the runbook and run a game day", 2),
}
PRACTICE_RULE = {
    "invariant_tests": "Q-TEST-001",
    "contract_tests": "Q-TEST-002",
    "threat_model": "Q-SEC-001",
    "secrets_managed": "Q-SEC-002",
    "slo_alerts": "Q-OBS-001",
    "tracing": "Q-OBS-002",
    "rollback_plan": "Q-OPS-001",
    "runbook": "Q-OPS-002",
}
PHASES = {4: "Gate: before anything else", 3: "Before the first real money moves", 2: "Before scaling traffic", 1: "Ongoing"}

ALL = {k: True for k in PRACTICES}


def _p(**missing: bool) -> dict:
    return {**ALL, **{k: False for k in missing}}


DESIGNS = {
    "premium-ledger": {
        "label": "Premium collection ledger: replace a synchronous posting call",
        "problem": "Premium payments are posted to the ledger by a synchronous call from the order service. Retries double-post, "
        "peak load is rising, and reconciliation is a monthly spreadsheet.",
        "target_tps": 1200,
        "budget": 4000,
        "deadline_weeks": 8,
        "chosen": "event-log",
        "options": {
            "outbox-postgres": {
                "label": "Postgres ledger with idempotency keys and a transactional outbox",
                "components": 3, "new_to_team": 0, "max_tps": 1800, "monthly_cost": 1900,
                "idempotent_intake": True, "retry_dedupe": True, "reconciliation": True, "single_writer": True,
                "practices": _p(tracing=0, runbook=0, slo_alerts=0),
            },
            "event-log": {
                "label": "Event-sourced ledger on a streaming platform",
                "components": 6, "new_to_team": 3, "max_tps": 9000, "monthly_cost": 5200,
                "idempotent_intake": True, "retry_dedupe": True, "reconciliation": False, "single_writer": False,
                "practices": _p(invariant_tests=0, threat_model=0, rollback_plan=0),
            },
            "sharded-saga": {
                "label": "Sharded databases with a saga coordinator",
                "components": 5, "new_to_team": 2, "max_tps": 4000, "monthly_cost": 3800,
                "idempotent_intake": False, "retry_dedupe": True, "reconciliation": True, "single_writer": False,
                "practices": _p(contract_tests=0, secrets_managed=0),
            },
        },
    },
    "claims-payout": {
        "label": "Claims payout service: a payout run that must never pay twice",
        "problem": "A nightly batch pays approved claims. It is slow, cannot be rerun safely after a crash, and nobody can see "
        "whether a payout reached the bank.",
        "target_tps": 300,
        "budget": 2500,
        "deadline_weeks": 5,
        "chosen": "outbox-postgres",
        "options": {
            "outbox-postgres": {
                "label": "Postgres ledger with idempotency keys and a transactional outbox",
                "components": 3, "new_to_team": 0, "max_tps": 1800, "monthly_cost": 1500,
                "idempotent_intake": True, "retry_dedupe": True, "reconciliation": True, "single_writer": True,
                "practices": _p(invariant_tests=0, slo_alerts=0, rollback_plan=0, threat_model=0),
            },
            "event-log": {
                "label": "Event-sourced ledger on a streaming platform",
                "components": 6, "new_to_team": 3, "max_tps": 9000, "monthly_cost": 4600,
                "idempotent_intake": True, "retry_dedupe": True, "reconciliation": False, "single_writer": False,
                "practices": _p(),
            },
            "batch-rerun": {
                "label": "Keep the nightly batch, add a run table",
                "components": 2, "new_to_team": 0, "max_tps": 150, "monthly_cost": 600,
                "idempotent_intake": False, "retry_dedupe": False, "reconciliation": False, "single_writer": True,
                "practices": _p(),
            },
        },
    },
}


def check(design: dict) -> None:
    for k in ("target_tps", "budget", "deadline_weeks", "chosen", "options"):
        if k not in design:
            raise KeyError(k)
    if design["target_tps"] <= 0 or design["budget"] <= 0 or design["deadline_weeks"] <= 0:
        raise ValueError("target_tps, budget and deadline_weeks must be positive")
    if design["chosen"] not in design["options"]:
        raise ValueError("chosen must be one of the options")
    for name, o in design["options"].items():
        for k in ("components", "new_to_team", "max_tps", "monthly_cost", "idempotent_intake", "retry_dedupe", "reconciliation", "single_writer"):
            if k not in o:
                raise KeyError(f"{name}.{k}")
        if o["components"] < 0 or o["new_to_team"] < 0 or o["max_tps"] < 0 or o["monthly_cost"] < 0:
            raise ValueError(f"{name}: counts and costs must not be negative")
        o.setdefault("practices", {})


def _clamp(x: float) -> int:
    return max(0, min(100, round(x)))


def scores(design: dict, o: dict) -> dict:
    ratio = o["monthly_cost"] / design["budget"]
    return {
        "speed": _clamp(100 - 8 * o["components"] - 12 * o["new_to_team"]),
        "scalability": _clamp(100 * o["max_tps"] / (2 * design["target_tps"])),
        "reliability": _clamp(40 * o["idempotent_intake"] + 20 * o["retry_dedupe"] + 25 * o["reconciliation"] + 15 * o["single_writer"]),
        "cost": _clamp(100 * (1.5 - ratio)),
        "maintainability": _clamp(100 - 10 * o["components"] - 5 * o["new_to_team"]),
    }


def gates(design: dict, o: dict) -> list[str]:
    out = []
    if o["max_tps"] < design["target_tps"]:
        out.append(f"peak {o['max_tps']} tps is below the {design['target_tps']} tps target")
    if not o["idempotent_intake"]:
        out.append("intake is not idempotent, so a retry can post twice")
    if o["monthly_cost"] > 1.5 * design["budget"]:
        out.append(f"cost {o['monthly_cost']} is over 1.5 times the {design['budget']} budget")
    return out


def rank(design: dict, weights: dict | None = None) -> list[dict]:
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    total = math.fsum(w[a] for a in AXES)
    if total <= 0:
        raise ValueError("at least one weight must be above zero")
    rows = []
    for name, o in design["options"].items():
        s = scores(design, o)
        g = gates(design, o)
        rows.append({
            "option": name, "label": o.get("label", name), "scores": s,
            "total": round(math.fsum(w[a] * s[a] for a in AXES) / total, 1), "gates": g, "eligible": not g,
        })
    rows.sort(key=lambda r: (not r["eligible"], -r["total"], r["option"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def findings(design: dict, ranking: list[dict]) -> list[dict]:
    chosen = design["chosen"]
    row = next(r for r in ranking if r["option"] == chosen)
    out = []

    def add(rule: str, facts: dict) -> None:
        title, sev, fix, days = RULES[rule]
        out.append({"id": f"{rule}:{chosen}", "rule": rule, "title": title, "severity": sev, "fix": fix, "days": days,
                    "subject": chosen, "facts": facts, "phase": PHASES[sev]})

    if row["gates"]:
        add("G-OPT-001", {"gates": row["gates"]})
    top = ranking[0]
    if top["option"] != chosen and top["eligible"]:
        add("A-DEC-001", {"chosen_total": row["total"], "top": top["option"], "top_total": top["total"]})
    for key, rule in PRACTICE_RULE.items():
        if not design["options"][chosen]["practices"].get(key, False):
            add(rule, {"missing": PRACTICES[key]})
    out.sort(key=lambda f: (-f["severity"], f["id"]))
    return out


def plan(design: dict, found: list[dict]) -> dict:
    phases = []
    for sev in sorted(PHASES, reverse=True):
        items = [f for f in found if f["severity"] == sev]
        if items:
            phases.append({"phase": PHASES[sev], "items": [f["id"] for f in items], "days": sum(f["days"] for f in items)})
    needed = sum(p["days"] for p in phases)
    available = design["deadline_weeks"] * 5
    return {"phases": phases, "days_needed": needed, "days_available": available,
            "fits": needed <= available, "slack_days": available - needed}


def review(design: dict, weights: dict | None = None) -> dict:
    check(design)
    ranking = rank(design, weights)
    found = findings(design, ranking)
    return {"ranking": ranking, "findings": found, "plan": plan(design, found), "decision": decision(design, ranking, found)}


def decision(design: dict, ranking: list[dict], found: list[dict]) -> dict:
    chosen = design["chosen"]
    row = next(r for r in ranking if r["option"] == chosen)
    blockers = [f["id"] for f in found if f["severity"] >= 3]
    verdict = "reject" if row["gates"] else ("approve with conditions" if blockers else "approve")
    return {"chosen": chosen, "verdict": verdict, "conditions": blockers, "chosen_total": row["total"], "top": ranking[0]["option"]}


def adr(design: dict, result: dict) -> str:
    d = result["decision"]
    lines = [f"# Decision record: {d['chosen']}", "", f"Verdict: {d['verdict']}", "", "## Context", design.get("problem", ""), "",
             f"Targets: {design['target_tps']} tps peak, {design['budget']} per month, {design['deadline_weeks']} weeks.", "", "## Options"]
    for r in result["ranking"]:
        note = "; ".join(r["gates"]) if r["gates"] else "eligible"
        lines.append(f"- {r['rank']}. {r['option']}: {r['total']} ({note})")
    lines += ["", "## Conditions before launch"]
    lines += [f"- {c}" for c in d["conditions"]] or ["- none"]
    p = result["plan"]
    lines += ["", "## Plan", f"{p['days_needed']} working days of quality work against {p['days_available']} available "
              f"({'fits' if p['fits'] else 'over by ' + str(-p['slack_days'])})."]
    return "\n".join(lines)
