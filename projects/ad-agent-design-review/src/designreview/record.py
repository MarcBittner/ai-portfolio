"""The decision record an engineering team can build from."""
from . import catalogue as cat
from . import flow, plan, replay
from .design import Design


def markdown(d: Design, built: frozenset, weeks: dict | None) -> str:
    found = flow.findings(d, d.placed)
    advice = plan.advise(d, built, weeks)
    m = flow.metrics(d, d.placed)
    beyond = flow.over(d, d.placed)
    ready = not found and not beyond
    lines = [f"# {d.name}", "", *([d.goal, ""] if d.goal else []),
             f"**Decision: {'may ship' if ready else 'do not ship'}**", "",
             f"Used by: {d.asks}. Data region: {d.data_region.upper()}. Runs a day: {d.runs_per_day:,.0f}.", "",
             "| Limit | Now | Allowed |", "|---|---|---|",
             f"| Slowest path, p95 added up | {m.p95_ms:,} ms | {d.limits['p95_ms']:,.0f} ms |",
             f"| Running cost a month | ${m.monthly_usd:,.0f} | ${d.limits['monthly_usd']:,.0f} |",
             f"| Reviewer hours a day | {m.reviewer_hours_per_day:.1f} | {d.limits['reviewer_hours_per_day']:,.1f} |", ""]
    if found:
        lines += ["## Open paths", ""]
        lines += [f"- **{flow.RULES[f.rule]}.** {f.title}. Path: {' > '.join(f.path)}. {f.why}" for f in found] + [""]
    needed = plan.in_order(d, d.placed) if ready else plan.in_order(d,
        (d.placed | {(p["at"], p["use"]) for p in advice["adds"]}) - {(p["at"], p["use"]) for p in advice["removes"]})
    if needed:
        lines += ["## Controls and their contracts" if ready else "## Controls to add before it ships", ""]
        for at, use in needed:
            c = cat.CONTROLS[use]
            state = "" if ready or (at, use) in d.placed else " (missing)"
            lines += [f"### {c.title} at `{at}`{state}", "", f"- Must hold: {c.contract}", f"- When it fails: {c.fails}", f"- Still open: {c.leaves}", ""]
    if advice["state"] == "limits":
        lines += ["## No fix fits the limits", ""] + [
            f"- A fix would fit with {plan.LIMIT_WORDS[n['limit']].format(n['needs'])} (now {n['now']:,.0f})."
            for n in advice["nearest"]] + ([] if advice["nearest"] else [
            "- These have to move together: " + ", ".join(plan.LIMIT_WORDS[k].format(v) for k, v in advice["together"]["needs"].items()) + "."]) + [""]
    if advice["stuck"]:
        lines += ["## No control closes these", ""] + [f"- {s['title']}. {s['advice']}" for s in advice["stuck"]] + [""]
    if advice["options"]:
        lines += ["## Considered and not chosen", ""] + [
            f"- {cat.CONTROLS[o['use']].title} at `{o['at']}`: {o['why']}" for o in advice["options"]] + [""]
    if d.weak:
        lines += ["## In the design, but closes no path", ""] + [f"- {w['title']} at `{w['at']}`: {w['why']}" for w in d.weak] + [""]
    if d.assumed or d.unknown:
        lines += ["## Assumed", ""] + [f"- {x}" for x in d.assumed + d.unknown] + [""]
    seen = replay.run(d, d.placed)["count"]
    lines += ["## Proof", "", "Replayed on planted data with a stand-in model that copies all it reads and obeys every order: "
              + (f"{seen} {'breach' if seen == 1 else 'breaches'}." if seen else "no breach."), ""]
    return "\n".join(lines)
