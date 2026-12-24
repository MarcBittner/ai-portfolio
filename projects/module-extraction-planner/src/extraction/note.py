"""The decision as a page for Product and the other teams, in Markdown."""
from datetime import timedelta

from .advice import GAPS, ModuleAdvice, Report, number, plural

HEAD = {
    "next": "Cut {} next", "can": "{} can be cut, but it is not the best next step", "unsafe": "Do not cut {} this way",
    "no_room": "Do not cut {} now", "gap": "Do not decide on {} yet", "leave": "Leave {} where it is",
}
REPAIR = {
    "call": "a plain call inside the transaction", "retry": "a plain call that is retried",
    "outbox": "an outbox row and an idempotency key", "reserve": "a reservation, then an outbox row and an idempotency key",
}


def day(report: Report, week: int | None) -> str:
    if week is None:
        return "no end in sight"
    return f"week {week} ({(report.plan.starts_on + timedelta(days=7 * week - 3)).isoformat()})"


def note(report: Report, m: ModuleAdvice) -> str:
    most = "at most " if m.at_least else ""
    out = [f"# {HEAD[m.verdict].format(m.name)}", "", m.reason, "",
           f"- Work: {'at least ' if m.at_least else ''}{plural(m.weeks, 'engineer-week')}",
           f"- Lost last quarter to incidents across this boundary: {plural(m.lost_days, 'engineer-day')}",
           f"- First year, after the work and the cost of one more service: {most}{number(m.first_year)} engineer-weeks"]
    if m.verdict in ("next", "can"):
        out += [f"- Done: {day(report, m.fit.finish)}", "", "## What moves on the roadmap", ""]
        moved = [f"- {r['name']}: from {day(report, r['finish'])} to {day(report, m.fit.finishes[r['name']])}"
                 for r in report.roadmap if m.fit.finishes[r["name"]] != r["finish"]]
        out += moved or ["- Nothing"]
    shared = [w for w in m.boundary.work if w.kind == "shared"]
    if shared:
        out += ["", "## Transactions to split first", ""]
        out += [f"- {w.entry} ({', '.join(w.local)} with {', '.join(w.remote) or 'a lock on ' + ', '.join(w.tables)}): "
                f"{REPAIR[w.design]}" + ("" if w.safe else f". NOT SAFE, use {REPAIR[w.best_design]}") for w in shared]
    if m.boundary.gaps:
        out += ["", "## Still unknown", "", *(f"- {GAPS[g.kind].format(g.name)}" for g in m.boundary.gaps)]
    if m.verdict != "next" and report.next:
        best = next(x for x in report.modules if x.name == report.next)
        out += ["", "## Instead", "", f"- Cut {best.name}. {best.reason}"]
    return "\n".join(out) + "\n"
