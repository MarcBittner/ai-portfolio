"""The go-live note for the customer's steering group, written from the run on the screen."""
from .desk import Desk
from .labels import change


def days(n: float) -> str:
    return f"{n:g} day{'' if n == 1 else 's'}"


def note(desk: Desk, config: dict) -> str:
    w, run = desk.w, desk.run(config)
    questions = {q.id: q for q in w.questions}
    results = {r["id"]: r for r in run["questions"]}
    late = run["days"] - w.days_left
    head = f"Open to {run['people_open']} of {run['people']} people"
    if not run["people_open"]:
        head = "Do not open"
    elif late > 0:
        head += f", {days(late)} after the planned date"
    leaks = f"In {run['leaks']} question{'' if run['leaks'] == 1 else 's'} the" if run["leaks"] else "No"
    summary = (f"{len(questions) - run['failed']} of {len(questions)} agreed questions pass. "
               f"{leaks} prompt holds text the asker may not read. "
               f"Work needed: {days(run['days'])}, with {days(w.days_left)} left. "
               f"Prompt cost: ${run['cost']:,.0f} a month, ceiling ${w.cost_ceiling:,.0f}.")
    lines = [f"# {head}", "", f"{w.name}.", "", summary, "", "## Teams", ""]
    lines += [f"- {t['name']}: {'open' if t['open'] else 'wait'} ({t['people']} people). {t['why']}" for t in run["teams"]]
    lines += ["", "## Changes to make", ""]
    for r in desk.reasons(config):
        why = "Required by the filter rule." if r["rule"] else ""
        if r["without"]:
            why += (" " if why else "") + f"Without it these fail: {', '.join(r['without'])}."
        lines.append(f"- {change(r['knob'], r['to'])} ({days(r['days'])}). {why or 'No working question depends on it.'}")
    if not run["changes"]:
        lines.append("- None. This is the pilot as it runs today.")
    lines += ["", "## Still failing", ""]
    failing = [r for r in results.values() if not r["ok"]]
    lines += [f"- {r['id']} {questions[r['id']].team}: {questions[r['id']].text} {r['reason']}" for r in failing] or ["- Nothing."]
    held = [q for q in w.questions if q.held_back]
    passed = sum(results[q.id]["ok"] for q in held)
    method = ("Every question was run through cutting, search, filters and the refusal rule. "
              f"{passed} of {len(held)} held-back questions pass; they are not used to choose settings. "
              "The wording of a model's answer is not part of this check.")
    lines += ["", "## How this was checked", "", method]
    return "\n".join(lines) + "\n"
