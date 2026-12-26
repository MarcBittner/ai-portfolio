"""The message to the person who wrote the exercise."""
from .prove import Exercise


def write(ex: Exercise, report: dict, changes: list[str]) -> str:
    out = [f"Exercise: {ex.title}", ""]
    c = report["counts"]
    if report["ready"]:
        out.append(f"This one can go to learners. {report['summary']}.")
    else:
        out.append(f"Not yet for learners. {report['summary']}.")
        for n, f in enumerate(report["findings"], 1):
            out += ["", f"{n}. {f['title']}.", f"   {f['text']}"]
    if changes:
        out += ["", "Already changed in the draft:", *(f"- {x}" for x in changes)]
        out += ["", "Task as it stands:", ex.task, "", "Model answer as it stands:", ex.solution]
    for case in ex.cases:
        if case.kind == "edge" and case.id in ex.checker.runs_on:
            out += ["", f"New log for the checker, “{case.name}”. Right answer: {', '.join(case.expected) or 'nothing'}.", case.csv]
    if c.get("no log tells"):
        n = c["no log tells"]
        out += ["", f"Open: {n} slip{'' if n == 1 else 's'} gave the model answer's result on all logs. No log shows yet if this is wrong."]
    return "\n".join(out)
