"""Every sentence the page says about a bet, built from the computed facts."""
import math

from .engine import BetResult, Plan
from .models import Bet, Review

SKILL = {"agent": "agent engineering", "integration": "integration", "validation": "validation", "platform": "platform"}
SPECIALIST = {"agent": "agent engineer", "integration": "integration engineer", "validation": "validation specialist",
              "platform": "platform engineer"}
HUB = {"east": "East", "west": "West"}
DECISION = {"stop": "Stop", "continue": "Continue", "pause": "Pause", "wait": "Passed, waits", "transfer": "Transfer to product",
            "scale": "Scale"}
ASK = {"continue": "more time", "transfer": "a move to product", "scale": "to scale"}


def money(v: float) -> str:
    a = abs(v)
    text = f"${a / 1e6:.1f}M" if a >= 999_500 else f"${a / 1e3:.0f}K" if a >= 1000 else f"${a:.0f}"
    return "-" + text if v < 0 and text != "$0" else text


def case_money(v: float) -> str:
    return f"${v:,.2f}"


def pct(v: float) -> str:
    return f"{100 * v:.0f}%"


def floor_pct(v: float) -> str:
    """A low or high end is never shown on the wrong side of the bar because of rounding."""
    return f"{math.floor(1000 * v + 1e-9) / 10:.1f}%"


def bar(b: Bet) -> str:
    return f"{b.bar:.4g}%"


def plural(n, one: str, many: str | None = None) -> str:
    return f"{n:,.4g} {one if n == 1 else many or one + 's'}" if isinstance(n, float) else f"{n:,} {one if n == 1 else many or one + 's'}"


def short_text(short: list[dict]) -> str:
    return " and ".join(f"{s['weeks']:g} person-weeks of {SKILL[s['skill']]} in {HUB[s['hub']]}" for s in short)


def squad_text(b: Bet) -> str:
    return ", ".join(plural(n, SPECIALIST[s]) for s, n in b.squad.items() if n) or "nobody"


def extension(b: Bet, r: BetResult, weeks: int) -> str:
    n = r.extension_cases
    lead = f"{plural(weeks, 'more week')} would bring about {plural(n, 'more case')}."
    if n == 0:
        return f"At {r.cases_per_week:.2g} cases a week, {plural(weeks, 'more week')} would bring no more cases."
    if r.extension_needed is None:
        return f"{lead} Even if people kept all of them, the low end would stay under the {bar(b)} bar."
    return (f"{lead} To clear the bar, people must keep {r.extension_needed} of them. "
            f"On this log, {r.extension_likely} is the most to expect.")


FIX = {"owner": "name a process owner who signs the benefit", "gateway": "move its model calls behind the gateway"}


def todo(b: Bet, r: BetResult) -> list[str]:
    out = []
    if "evidence" in r.open_points:
        out.append(f"bring the low end over the {bar(b)} bar")
    if "people" in r.open_points:
        out.append(f"get {r.people_needed} people to use it, none with more than the allowed share")
    out += [FIX[k] for k in ("owner", "gateway") if k in r.open_points]
    if b.missing:
        out.append("add " + " and ".join(m.lower() for m in b.missing))
    return out


def join(items: list[str]) -> str:
    return items[0] if len(items) < 2 else ", ".join(items[:-1]) + " and " + items[-1]


def finding(b: Bet, r: BetResult, limit: int) -> str:
    share = f"People outside the squad kept {r.kept} of {r.cases} answers"
    match r.reason:
        case "nobody":
            return "The log holds no case from anyone outside the squad."
        case "missed":
            return f"{share}. Even the high end, {floor_pct(r.high)}, is under the {bar(b)} bar."
        case "loses_money":
            earned = r.low * b.value_per_case
            return f"People like it, but a case earns {case_money(earned)} and costs {case_money(r.cost_per_case)} to run." \
                if r.evidence == "proven" else \
                f"A case costs {case_money(r.cost_per_case)} to run and earns {case_money(r.high * b.value_per_case)} at best."
        case "extension_used":
            return f"{share}. That does not settle it, and the squad already had its one extension."
        case "cannot_settle":
            return f"{share}: too few to tell. {extension(b, r, limit)}"
        case "open":
            return f"{'Not settled yet' if r.evidence == 'open' else 'The result stands'}. Still to do: {join(todo(b, r))}."
    return f"{share}. The low end, {floor_pct(r.low)}, clears the {bar(b)} bar, and every other check passes."


def why(b: Bet, r: BetResult, q: Review) -> str:
    text = finding(b, r, q.rules.extension_weeks)
    if r.decision == "wait":
        return f"{text} It waits because the hubs are short of {short_text(r.short)}."
    if r.decision == "pause":
        return f"{text} It pauses: its squad is needed on work that passed, which would be short of {short_text(r.short)}."
    if r.decision == "stop" and r.advice != "stop":
        return f"{text} You stopped it."
    if r.decision == "continue" and r.overruled:
        return f"{text} You gave it {plural(r.weeks, 'more week')} anyway."
    return text


def checks(b: Bet, r: BetResult, q: Review) -> list[dict]:
    rules = q.rules
    open_ = set(r.open_points)
    seen = f"{r.kept} of {r.cases} kept: {pct(r.rate)}, range {floor_pct(r.low)} to {floor_pct(r.high)}" if r.cases else "No case"
    return [
        {"key": "evidence", "state": {"proven": "ok", "missed": "fail", "open": "open"}[r.evidence] if r.cases else "fail",
         "label": "Do people keep its answers?", "found": seen, "needs": f"Low end at {bar(b)} or more"},
        {"key": "people", "state": "open" if "people" in open_ else "ok", "label": "Is it more than a few fans?",
         "found": f"{plural(r.people, 'person', 'people')} in the last 2 weeks, the busiest has {pct(r.top_share)} of the cases",
         "needs": f"{r.people_needed} or more, none above {rules.top_share_pct:g}%"},
        {"key": "money", "state": "fail" if r.reason == "loses_money" else "ok", "label": "Does a case pay for itself?",
         "found": f"Earns {case_money(r.low * b.value_per_case)}, costs {case_money(r.cost_per_case)}", "needs": "Earns more than it costs"},
        {"key": "owner", "state": "open" if "owner" in open_ else "ok", "label": "Does the business own the process?",
         "found": b.owner or "No owner named", "needs": "A named process owner"},
        {"key": "gateway", "state": "open" if "gateway" in open_ else "ok", "label": "Does its spend go through the gateway?",
         "found": f"{pct(r.gateway_share)}: {money(r.seen_cost)} in the log, {money(b.invoice)} invoiced" if b.invoice
         else "No invoice given, so not checked", "needs": f"{rules.gateway_pct:g}% or more"},
        {"key": "standards", "state": "open" if b.missing else "ok", "label": "Is it built to the platform standards?",
         "found": "Missing: " + join([m.lower() for m in b.missing]) if b.missing else "Tracing, rollback, guardrail tests, access review",
         "needs": "All four in place"},
    ]


def next_step(b: Bet, r: BetResult) -> str:
    match r.decision:
        case "stop":
            return f"The squad ({squad_text(b)}) is free for other work from today."
        case "continue":
            goal = join(todo(b, r)) if r.open_points else "no open check"
            return f"{plural(r.weeks, 'week')}, then back to the gate. The task: {goal}."
        case "pause":
            return "Keep the log and the notes. It comes back to the next gate review."
        case "wait":
            return "Leave the pilot running. Its squad helps the work that goes first, and it starts when the missing people are free."
    return f"The squad goes with it: {squad_text(b)}. No handover to another team."


def headline(q: Review, p: Plan) -> str:
    n = {k: sum(r.decision == k for r in p.bets) for k in DECISION}
    parts = [f"{n['transfer'] + n['scale']} can go", *([f"{n['wait']} passed but waits for people" if n["wait"] == 1 else
             f"{n['wait']} passed but wait for people"] if n["wait"] else []),
             *([f"{n['continue']} {'gets' if n['continue'] == 1 else 'get'} more time"] if n["continue"] else []),
             *([f"{n['pause']} {'pauses' if n['pause'] == 1 else 'pause'}"] if n["pause"] else []),
             *([f"{n['stop']} should stop"] if n["stop"] else [])]
    return f"{plural(p.asked, 'squad asks', 'squads ask')} to move on. {join(parts)}."


def change(p: Plan, names: dict[str, str]) -> str | None:
    """What the reader's own calls did to everybody else."""
    if not p.pushed_out and not p.brought_in and abs(p.net_change) < 1:
        return None
    parts = []
    if p.pushed_out:
        parts.append(f"{join([names[i] for i in p.pushed_out])} no longer {'fits' if len(p.pushed_out) == 1 else 'fit'}")
    if p.brought_in:
        parts.append(f"{join([names[i] for i in p.brought_in])} {'gets' if len(p.brought_in) == 1 else 'get'} the place instead"
                     if p.pushed_out else f"{join([names[i] for i in p.brought_in])} now {'fits' if len(p.brought_in) == 1 else 'fit'}")
    text = ". ".join(parts) + ". " if parts else ""
    way = "less" if p.net_change < 0 else "more"
    return f"{text}The quarter starts work worth {money(abs(p.net_change))} a year {way} than the advice."


def hire(p: Plan, names: dict[str, str]) -> str | None:
    h = p.next_hire
    if not h:
        return None
    instead = f" in place of {join([names[i] for i in h['drops']])}" if h["drops"] else ""
    return (f"One more {SPECIALIST[h['skill']]} in {HUB[h['hub']]} would start {join([names[i] for i in h['starts']])}{instead}, "
            f"worth {money(h['net'])} a year more.")


def minutes(q: Review, p: Plan) -> str:
    by_id, names = {b.id: b for b in q.bets}, {b.id: b.name for b in q.bets}
    lines = ["AI Labs gate review", "", headline(q, p), f"Work that starts this quarter is worth {money(p.net)} a year after running cost.", ""]
    for kind, label in DECISION.items():
        rows = [r for r in p.bets if r.decision == kind]
        for r in rows:
            b = by_id[r.id]
            lines.append(f"{label.upper()}: {b.name} ({b.function}, {HUB[b.hub]})")
            lines.append(f"  {why(b, r, q)}")
            lines.append(f"  Next: {next_step(b, r)}")
            if r.overruled:
                lines.append(f"  This is a call by the review, against the advice ({r.advice}).")
    for extra in (change(p, names), hire(p, names)):
        if extra:
            lines += ["", extra]
    return "\n".join(lines)
