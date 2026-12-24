"""Runs one gate rule over releases that already happened, with only what was known on each day."""

from dataclasses import replace
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .tables import Data, Escape, Release, Row

MIN_HISTORY = 5
Text = Annotated[str, Field(max_length=300)]


class Rule(BaseModel):
    failed: bool
    reruns: Literal["accept", "hold", "excuse"]
    flicker_percent: int = Field(ge=1, le=100)
    unproven: bool
    scope: Literal["changed", "all"]
    teams_off: list[Text] = Field(default=[], max_length=400)
    hold_hours: float = Field(ge=0, le=1000, allow_inf_nan=False)
    sev1_hours: float = Field(ge=0, le=10_000, allow_inf_nan=False)
    done: list[Text] = Field(default=[], max_length=1000)


def excused(row: Row, rule: Rule) -> bool:
    return (rule.reruns == "excuse" and row.earlier_runs >= MIN_HISTORY
            and row.earlier_reruns * 100 >= rule.flicker_percent * row.earlier_runs)


def after_repairs(rel: Release, flow: str, done: set[str] | frozenset[str]) -> list[Row]:
    """The results as they would have been with these repairs in place. A repaired test tells the truth:
    red when a defect came through on its flow, green when none did."""
    rows = rel.rows.get(flow, [])
    if not done or rel.waiting:
        return rows
    truth = "failed" if flow in rel.escapes else "passed"
    out = []
    for row in rows:
        fixed = ((row.result == "rerun" and f"steady_test:{row.test}" in done)
                 or (row.result in ("blocked", "not_run") and f"working_env:{row.test}" in done)
                 or (row.result == "passed" and truth == "failed" and f"stronger_test:{flow}" in done))
        out.append(replace(row, result=truth) if fixed else row)
    if f"new_test:{flow}" in done:
        out.append(Row(f"New test for {flow}", flow, "new", truth))
    return out


def flow_reasons(rows: list[Row], flow: str, rule: Rule) -> list[dict]:
    out = []
    for r in rows:
        if r.result == "failed" and rule.failed:
            out.append({"flow": flow, "test": r.test, "text": f"{r.test} failed."})
        elif r.result == "rerun" and rule.reruns != "accept" and not excused(r, rule):
            text = f"{r.test} passed only on a rerun."
            if rule.reruns == "excuse":
                text += (f" It needed one in {r.earlier_reruns} of {r.earlier_runs} earlier releases, "
                         + ("too few to call it noise." if r.earlier_runs >= MIN_HISTORY
                            else f"and {MIN_HISTORY} are needed to call it noise."))
            out.append({"flow": flow, "test": r.test, "text": text})
    if out or not rule.unproven:
        return out
    if any(r.result == "passed" or (r.result == "rerun" and rule.reruns == "accept") for r in rows):
        return out
    if not rows:
        text = f"There is no test for {flow}."
    elif any(r.result == "failed" for r in rows):
        text = f"No test on {flow} passed."
    elif any(r.result == "rerun" for r in rows):
        text = f"The only answer for {flow} comes from a test that often needs a rerun."
    else:
        text = f"No test on {flow} gave an answer: " + ", ".join(
            f"{r.test} {'was blocked' if r.result == 'blocked' else 'did not run'}" for r in rows) + "."
    return [{"flow": flow, "test": "", "text": text}]


def flows_in_scope(rel: Release, rule: Rule) -> list[str]:
    return rel.flows + ([f for f in rel.rows if f not in rel.flows] if rule.scope == "all" else [])


def release_reasons(rel: Release, rule: Rule) -> list[dict]:
    done = frozenset(rule.done)
    return [x for f in flows_in_scope(rel, rule) for x in flow_reasons(after_repairs(rel, f, done), f, rule)]


def how_it_got_past(rel: Release, flow: str) -> str:
    found = {r.result for r in rel.rows.get(flow, [])}
    if "failed" in found:
        return "red"
    if "rerun" in found:
        return "rerun"
    if found & {"blocked", "not_run"}:
        return "not_run"
    return "green" if found else "no_test"


def worth(escapes: list[Escape], rule: Rule) -> float:
    return sum(e.hours + (rule.sev1_hours if e.severity == 1 else 0) for e in escapes)


def _why_missed(rel: Release, flow: str, rule: Rule, off: bool) -> str:
    if off:
        return f"The gate is off for {rel.team}."
    rows = after_repairs(rel, flow, frozenset(rule.done))
    if flow not in flows_in_scope(rel, rule):
        return "The release did not list this flow as changed, so the gate did not look."
    if any(r.result == "failed" for r in rows):
        return "A test was red, and this rule lets red tests through."
    reruns = [r for r in rows if r.result == "rerun"]
    if reruns:
        if rule.reruns == "accept":
            return "This rule takes a pass on a rerun as a pass."
        r = reruns[0]
        return (f"{r.test} had needed a rerun in {r.earlier_reruns} of {r.earlier_runs} earlier releases, "
                "so this one was excused as noise.")
    if not rows:
        return "There is no test on this flow, and this rule does not ask for one."
    if any(r.result == "passed" for r in rows):
        return "The tests that ran were green. No gate rule can see this one; the test has to check more."
    return "No test gave an answer, and this rule does not ask for one."


def _row_view(r: Row, rule: Rule) -> dict:
    return {"test": r.test, "flow": r.flow, "layer": r.layer, "result": r.result,
            "excused": r.result == "rerun" and excused(r, rule),
            "earlier_runs": r.earlier_runs, "earlier_reruns": r.earlier_reruns}


def _would(rel: Release, rule: Rule) -> tuple[list[dict], list[Escape]]:
    """The reasons to hold, and the escaped defects a hold for those reasons would have looked at."""
    reasons = release_reasons(rel, rule)
    hit = {x["flow"] for x in reasons}
    return reasons, [e for f, es in rel.escapes.items() if f in hit for e in es]


def _not_proven(rel: Release, reasons: list[dict], rule: Rule) -> list[str]:
    """For a waiting release that nothing holds: the changed flows on which no test gave a clean pass."""
    if reasons or not rel.waiting:
        return []
    return [x["text"] for x in release_reasons(rel, rule.model_copy(update={"unproven": True}))]


def _view(rel: Release, reasons: list[dict], stopped: list[Escape], rule: Rule) -> dict:
    off = rel.team in rule.teams_off
    held = bool(reasons) and not off
    if rel.waiting:
        kind = "waiting"
    elif not rel.escapes:
        kind = "good_held" if held else "clear"
    elif held:
        kind = "stopped" if stopped else "held_other"
    else:
        kind = "missed"
    flows = list(dict.fromkeys([*rel.flows, *rel.rows, *rel.escapes]))
    rows = [_row_view(r, rule) for f in flows for r in after_repairs(rel, f, frozenset(rule.done))]
    return {"release": rel.id, "team": rel.team, "date": rel.day.isoformat(), "flows": rel.flows, "kind": kind,
            "held": held, "gate_off": off, "reasons": reasons, "unproven": _not_proven(rel, reasons, rule), "rows": rows,
            "escapes": [e.id for es in rel.escapes.values() for e in es]}


def _advice(team: str, items: list[tuple[Release, list[dict], list[Escape]]], rule: Rule) -> dict:
    """What the gate does for this team if it is on, whatever the switch says now."""
    escapes = [e for rel, _, _ in items for es in rel.escapes.values() for e in es]
    stopped = [e for _, _, hit in items for e in hit]
    holds = sum(bool(reasons) for _, reasons, _ in items)
    good = sum(bool(reasons) and not rel.escapes for rel, reasons, _ in items)
    saved, cost = worth(stopped, rule), holds * rule.hold_hours
    net = saved - cost
    if stopped and net > 0:
        advice = "on"
    elif stopped:
        advice = "repair"
    elif escapes:
        advice = "blind"
    else:
        advice = "off"
    return {"team": team, "releases": len(items), "escapes": len(escapes), "stopped": len(stopped),
            "sev1": sum(e.severity == 1 for e in escapes), "sev1_stopped": sum(e.severity == 1 for e in stopped),
            "holds": holds, "good_held": good, "saved": round(saved, 1), "cost": round(cost, 1), "net": round(net, 1),
            "advice": advice, "on": team not in rule.teams_off}


def team_table(data: Data, rule: Rule) -> list[dict]:
    by_team: dict[str, list] = {}
    for rel in data.releases:
        if not rel.waiting:
            by_team.setdefault(rel.team, []).append((rel, *_would(rel, rule)))
    return [_advice(t, items, rule) for t, items in sorted(by_team.items())]


def add_up(teams: list[dict]) -> dict:
    out = {k: sum(t[k] for t in teams) for k in ("stopped", "sev1_stopped", "holds", "good_held", "saved", "cost")}
    return out | {"net": round(out["saved"] - out["cost"], 1), "teams_on": len(teams)}


def replay(data: Data, rule: Rule) -> dict:
    escapes, releases, waiting = [], [], []
    for rel in data.releases:
        reasons, hit = _would(rel, rule)
        view = _view(rel, reasons, hit, rule)
        (waiting if rel.waiting else releases).append(view)
        for flow, es in rel.escapes.items():
            for e in es:
                ok = view["held"] and e in hit
                why = (" ".join(x["text"] for x in reasons if x["flow"] == flow) if ok
                       else _why_missed(rel, flow, rule, view["gate_off"]))
                escapes.append({"id": e.id, "release": rel.id, "team": rel.team, "flow": flow, "severity": e.severity,
                                "hours": e.hours, "found": e.found.isoformat(), "what": e.what, "stopped": ok,
                                "path": how_it_got_past(rel, flow), "why": why})
    escapes.sort(key=lambda e: (e["severity"], -e["hours"]))
    teams = team_table(data, rule)
    totals = add_up([t for t in teams if t["on"]]) | {
        "releases": len(releases), "escapes": len(escapes), "sev1": sum(e["severity"] == 1 for e in escapes),
        "good": sum(not r["escapes"] for r in releases)}
    return {"totals": totals, "teams": teams, "escapes": escapes, "releases": releases, "waiting": waiting}
