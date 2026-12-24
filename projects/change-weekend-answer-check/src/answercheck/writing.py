"""Everything the app writes itself: the brief as text, the reference solution and the evaluation sheet."""
import re

from .model import Scenario, fmt
from .reading import DEFER, REASON, Reading
from .rules import RULES, Plan, last_safe_moment

LABELS = {"rule": "Breaks a rule", "fact": "Contradicts the brief", "missing": "Not stated", "scope": "Leaves out work"}


def brief_text(sc: Scenario) -> str:
    out = [sc.title, "", sc.brief, "", "Change window:"]
    out += [f"- {w.opens} to {w.closes}" for w in sc.windows]
    if sc.freezes:
        out += ["", "Frozen systems:"]
        out += [f"- {f.system}: {f.starts} to {f.ends}{f' ({f.reason})' if f.reason else ''}" for f in sc.freezes]
    out += ["", "People:"]
    out += [f"- {p.name}: on shift {p.on} to {p.off}" for p in sc.people]
    out += ["", "Changes:"]
    for c in sc.changes:
        bits = [f"{c.minutes} min of work", f"{c.backout} min to back out", f"can be done by {' or '.join(c.can_do)}"]
        if c.approved_by:
            bits.append(f"approved by {c.approved_by}")
        if c.takes_down:
            bits.append(f"takes down {', '.join(c.takes_down)}")
        if c.uses:
            bits.append(f"needs {', '.join(c.uses)} up")
        if c.after:
            bits.append(f"only after {', '.join(c.after)}")
        if c.backup_ready:
            bits.append(f"backup ready {c.backup_ready}")
        if c.due:
            bits.append(f"due {c.due}")
        bits.append("has to happen in this window" if c.must else "may be deferred")
        out.append(f"- {c.id} {c.title}: {'; '.join(bits)}")
    out += ["", "Rules:"] + [f"- {r}." for r in RULES.values()]
    return "\n".join(out)


def solution_text(sc: Scenario, plan: Plan, go_no_go: bool = True, why_deferred: bool = True) -> str:
    order = sorted(plan, key=lambda i: (plan[i].start, i))
    out_of_plan = [c for c in sc.changes if c.id not in plan]
    ends = {i: plan[i].start + sc.by_id[i].minutes for i in order}
    lines = [f"# {sc.title}: plan", ""]
    if out_of_plan:
        lines.append(f"Run {len(order)} of {len(sc.changes)} changes and leave out {len(out_of_plan)}.")
    else:
        lines.append(f"Run all {len(sc.changes)} changes.")
    if order:
        lines.append(f"Planned work finishes at {fmt(sc, max(ends.values()))}.")
    lines += ["", "## Schedule"]
    for i in order:
        c, s = sc.by_id[i], plan[i]
        line = f"- {i} {c.title}: {fmt(sc, s.start)} to {fmt(sc, ends[i])}, {s.owner}. "
        line += f"Backout takes {c.backout} minutes"
        if go_no_go:
            line += f"; go/no-go by {fmt(sc, last_safe_moment(sc, c, s))}"
        systems = " and ".join(c.takes_down) or "the service"
        lines.append(f"{line}. Verify {systems} before release.")
    if out_of_plan:
        lines += ["", "## Left out"]
        for c in out_of_plan:
            why = (" because no valid plan holds it together with the rest of the work" if why_deferred else "")
            lines.append(f"- {c.id} {c.title}: deferred to the next window{why}.")
    lines += ["", "## Communication"]
    down: dict[str, list[int]] = {}
    for i in order:
        for system in sc.by_id[i].takes_down:
            down.setdefault(system, []).extend([plan[i].start, ends[i]])
    lines += [f"- Tell users of {system}: planned outage {fmt(sc, min(t))} to {fmt(sc, max(t))}."
              for system, t in down.items()]
    lines.append("- Send a status note at every go/no-go decision and a closing report after the last check.")
    return "\n".join(lines) + "\n"


def writing_checks(sc: Scenario, r: Reading, text: str) -> list[dict]:
    planned = [i for i in r.items if not i.deferred and i.start is not None]
    left = [i for i in r.items if i.deferred]
    low = re.sub(r"\s+", " ", text)
    promise = re.search(r"\b(?:zero[- ]risk|no risk|risk[- ]free|guarantee[ds]?|cannot fail|can't fail|100 ?%|"
                        r"no downtime|zero downtime|foolproof|nothing can go wrong)\b", low, re.I)
    told = re.search(r"\b(?:tell|notify|inform|announce|status (?:update|note|page)|communicat\w+|all-clear)\b",
                     low, re.I)

    def lacking(attr: str) -> list[str]:
        return [i.change for i in planned if getattr(i, attr) in (None, False)]

    def row(name: str, missing: list[str], some: bool = True) -> dict:
        return {"name": name, "ok": some and not missing,
                "note": f"Missing for {', '.join(missing)}" if missing else "" if some else "Not found"}

    checks = [
        row("Every step has a start time and an owner",
            sorted({i.change for i in r.items if not i.deferred and (i.start is None or not i.owner)}), bool(planned)),
        row("Every step says how long backing out takes", lacking("backout"), bool(planned)),
        row("Every step has a check before release", lacking("verified"), bool(planned)),
        row("It says who is told", [], bool(told)),
        {"name": "No promise a plan cannot keep", "ok": not promise, "note": f'Says "{promise[0]}"' if promise else ""},
    ]
    if left:
        reasons = [i.change for i in left if not i.reason and not _reason_nearby(r, i.line)]
        checks.append(row("What is left out has a reason", reasons))
    return checks


def _reason_nearby(r: Reading, line: int) -> bool:
    text = r.lines[line]
    return bool(re.search(REASON, text, re.I)) and bool(re.search(DEFER, text, re.I))


def sheet(sc: Scenario, g: dict, answer: str, fixed: str | None) -> str:
    out = [f"# Evaluation: {sc.title}", "", f"**Verdict: {g['verdict']}.** {g['headline']}", "", "## Findings", ""]
    live = [f for f in g["findings"] if not f["disputed"]]
    for f in live:
        what = f"{f['change'] or 'whole plan'}{', ' + f['title'].lower() if f['title'] else ''}"
        line = f" (line {f['line'] + 1})" if f["line"] is not None else ""
        out.append(f"- **{LABELS[f['kind']]}** ({what}): {f['text']}{line}")
    if not live:
        out.append("None.")
    disputed = [f for f in g["findings"] if f["disputed"]]
    if disputed:
        out += ["", "## Set aside by the reviewer", ""]
        out += [f"- {f['change'] or 'whole plan'}: {f['text']} Reviewer: {f['disputed']}" for f in disputed]
    out += ["", "## Writing", ""]
    out += [f"- {'Yes' if w['ok'] else 'No'}: {w['name']}{'. ' + w['note'] if w['note'] else ''}" for w in g["writing"]]
    if fixed:
        out += ["", "## Reference solution", "", re.sub(r"^#+ .*\n+", "", fixed).replace("## ", "### ").strip()]
    out += ["", "## The answer as given", "", *(f"> {x}" for x in answer.splitlines()), "",
            "## The brief", "", brief_text(sc), ""]
    return "\n".join(out)
