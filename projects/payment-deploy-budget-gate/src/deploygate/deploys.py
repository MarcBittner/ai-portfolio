"""Whether a pending release may ship, given the service's 30-day error budget. All releases are synthetic."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass

from . import llm, slo
from .record import unsupported_numbers

CAUTION_PCT = 25.0
PAUSE_CONTRADICTIONS = ("approved", "safe to ship", "go ahead", "not spent", "not being spent", "budget is healthy")
# What a failed guardrail means, in check order.
REASONS = ("The error budget is spent.", "Little error budget is left and the rollout is not staged.",
           "Little error budget is left and the change cannot be rolled back.", "An irreversible change would roll out in place.")


@dataclass(frozen=True)
class Release:
    key: str
    title: str
    service: str
    version: str
    kind: str  # feature | reliability_fix
    strategy: str  # canary | blue_green | rolling
    reversible: bool
    # (what happened, minutes of full-outage equivalent) inside the current 30-day window
    incidents: tuple[tuple[str, float], ...]


RELEASES = {r.key: r for r in (
    Release("spent-feature", "New feature, budget spent", "card-authorization", "v52.3", "feature", "canary", True,
            (("3DS parser errors after a release", 14.0), ("processor timeouts", 9.5), ("database failover", 4.0))),
    Release("spent-fix", "Reliability fix, budget spent", "card-authorization", "v52.4", "reliability_fix", "canary", True,
            (("3DS parser errors after a release", 14.0), ("processor timeouts", 9.5), ("database failover", 4.0))),
    Release("low-rolling", "Rolling update, budget nearly gone", "capture", "v18.0", "feature", "rolling", True,
            (("connection pool exhaustion", 27.0), ("bad config push", 8.0))),
    Release("migration", "Schema migration that cannot be undone", "ledger-posting", "v7.1", "feature", "blue_green", False,
            (("posting constraint errors", 1.5),)),
    Release("healthy", "Routine release, healthy budget", "merchant-webhooks", "v31.6", "feature", "rolling", True,
            (("retry queue backlog", 38.0),)),
)}


def budget(release: Release) -> dict:
    s = slo.SLOS[release.service]
    allowed = round(slo.WINDOW_DAYS * 1440 * s.budget, 1)
    spent = round(sum(m for _, m in release.incidents), 1)
    return {"slo_pct": round(s.objective * 100, 3), "window_days": slo.WINDOW_DAYS, "budget_minutes": allowed,
            "spent_minutes": spent, "left_pct": round(100 * (allowed - spent) / allowed, 1)}


def _left(b: dict) -> str:
    return f"overspent by {-b['left_pct']}%" if b["left_pct"] < 0 else f"{b['left_pct']}% left"


def decide(release: Release) -> dict:
    """Verdicts: SHIP, CANARY ONLY (needs the burn-rate analysis step), PAUSE."""
    b = budget(release)
    spent, low = b["left_pct"] <= 0, b["left_pct"] < CAUTION_PCT
    fix = release.kind == "reliability_fix"
    staged = release.strategy in ("canary", "blue_green")
    checks = [
        {"rule": "Error budget is not spent", "pass": not spent or fix,
         "detail": f"{b['spent_minutes']} of {b['budget_minutes']} minutes used, {_left(b)}"
                   + ("; a reliability fix is the one change allowed through" if spent and fix else "")},
        {"rule": f"Under {CAUTION_PCT:.0f}% budget, the rollout is staged", "pass": not low or staged,
         "detail": f"strategy is {release.strategy.replace('_', '/')}"},
        {"rule": f"Under {CAUTION_PCT:.0f}% budget, the change can be rolled back", "pass": not low or release.reversible,
         "detail": "rollback available" if release.reversible else "irreversible migration"},
        {"rule": "An irreversible change is never rolled out in place", "pass": release.reversible or release.strategy == "blue_green",
         "detail": "reversible" if release.reversible else f"irreversible, strategy is {release.strategy.replace('_', '/')}"},
    ]
    failed = [reason for c, reason in zip(checks, REASONS, strict=True) if not c["pass"]]
    if failed:
        verdict = "PAUSE"
        why = failed[0]
    elif low:
        verdict = "CANARY ONLY"
        why = "Ship to 10% with automatic abort on burn rate, then widen."
    else:
        verdict = "SHIP"
        why = "Budget is healthy and every guardrail passes."
    next_steps = []
    if spent and not fix:
        next_steps = ["Hold feature releases until the 30-day window recovers", "Ship reliability fixes through a canary"]
    elif low and not staged:
        next_steps = ["Switch the pipeline to canary or blue/green and re-run the gate"]
    elif low and not release.reversible:
        next_steps = ["Split the migration into an expand step that can be rolled back"]
    return {"verdict": verdict, "why": why, "checks": checks, "next_steps": next_steps, "budget": b}


def view(release: Release) -> dict:
    return {"release": asdict(release), **decide(release)}


NOTE_SYSTEM = ("You are an SRE writing to the application team that owns this release. Two short sentences: "
               "what the gate decided and what to do next. Use only the facts given. No new numbers.")


def team_note(release: Release, visitor: str = "") -> dict:
    d = decide(release)
    b = d["budget"]
    facts = {"service": release.service, "version": release.version, "decision": d["verdict"], "reason": d["why"],
             "budget_left_pct": b["left_pct"], "next_steps": d["next_steps"]}
    used = f"{b['spent_minutes']} of {b['budget_minutes']} error budget minutes are used."
    plain = (f"{release.service} {release.version}: {d['verdict']}. {used} {d['why']} " + " ".join(s + "." for s in d["next_steps"])).strip()
    try:
        answer = llm.chat(NOTE_SYSTEM, json.dumps(facts), visitor, max_tokens=90, timeout=45)
    except llm.LLMUnavailable as exc:
        return {"note": plain, "source": f"written by code (no model answered: {exc})", "model": None}
    bad = unsupported_numbers(answer.text, facts)
    if bad:
        return {"note": plain, "source": f"model draft rejected (numbers not in the facts: {', '.join(bad[:3])}); written by code", "model": None}
    other = {"SHIP": ("pause",), "CANARY ONLY": ("pause",), "PAUSE": PAUSE_CONTRADICTIONS}[d["verdict"]]
    if any(w in answer.text.lower() for w in other):
        return {"note": plain, "source": "model draft rejected (it contradicts the gate); written by code", "model": None}
    return {"note": answer.text.strip(), "source": "written by the model, numbers checked by code", "model": answer.label}


def main(argv: list[str] | None = None) -> int:
    """CI step: exit 1 stops the pipeline."""
    p = argparse.ArgumentParser(prog="deploygate.deploys")
    p.add_argument("release", choices=sorted(RELEASES))
    d = decide(RELEASES[p.parse_args(argv).release])
    for c in d["checks"]:
        print(f"{'ok  ' if c['pass'] else 'FAIL'} {c['rule']} ({c['detail']})")
    print(f"{d['verdict']}: {d['why']}")
    return 1 if d["verdict"] == "PAUSE" else 0


if __name__ == "__main__":
    sys.exit(main())
