"""Verify a worked solution line by line and name the first misconception.

Verification is exact (Fractions), never the model's opinion.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from fractions import Fraction

from .expr import ParseError, Sides, fmt, parse_equation, solset

MISCONCEPTIONS = {
    "partial_distribution": ("distribution", "multiplied the number into only the first term of the bracket"),
    "move_no_flip": ("inverse_ops", "moved a term across the equals sign without changing its sign"),
    "partial_division": ("division", "divided only some of the terms by the same number"),
    "one_sided": ("balance", "changed one side of the equation without a matching change on the other (or combined terms wrongly)"),
    "arithmetic": ("arithmetic", "made an arithmetic slip"),
}


@dataclass
class StepResult:
    n: int
    text: str
    status: str
    note: str = ""
    misconception: str = ""
    skill: str = ""


def _bugs(prev_text: str, prev: Sides):
    aL, bL, aR, bR = prev
    yield "partial_distribution", parse_equation(prev_text, buggy=True)
    yield "move_no_flip", (aL + aR, bL, Fraction(0), bR)
    yield "move_no_flip", (Fraction(0), bL, aR + aL, bR)
    yield "move_no_flip", (aL, Fraction(0), aR, bR + bL)
    yield "move_no_flip", (aL, bL + bR, aR, Fraction(0))
    ks = {abs(c) for c in prev if c != 0} | {Fraction(2), Fraction(3)}
    for k in sorted(ks):
        if k == 1:
            continue
        for skip in range(4):
            yield "partial_division", tuple(c if i == skip else c / k for i, c in enumerate(prev))


def diagnose(prev_text: str, prev: Sides, new: Sides) -> str:
    try:
        bugs = list(_bugs(prev_text, prev))
    except ParseError:
        bugs = []
    for name, out in bugs:
        if tuple(out) == new:
            return name
    for name, out in bugs:
        if name != "partial_division" and solset(tuple(out)) == solset(new):
            return name
    changed_left = new[:2] != prev[:2]
    changed_right = new[2:] != prev[2:]
    if changed_left != changed_right:
        return "one_sided"
    return "arithmetic"


def is_final(s: Sides) -> bool:
    return (s[0] == 1 and s[1] == 0 and s[2] == 0) or (s[2] == 1 and s[3] == 0 and s[0] == 0)


def analyze(problem_text: str, steps: list[str]) -> dict:
    start = parse_equation(problem_text)
    want = solset(start)
    prev_text, prev, results = problem_text, start, []
    first_error: StepResult | None = None
    finished = False
    for i, raw in enumerate(steps, 1):
        text = raw.strip()
        if not text:
            continue
        try:
            cur = parse_equation(text)
        except ParseError as e:
            r = StepResult(i, text, "unreadable", str(e))
            results.append(r)
            first_error = first_error or r
            break
        if solset(cur) == solset(prev):
            note = "keeps the same solution as the line before"
            status = "ok" if first_error is None else "ok_given_error"
            if first_error is not None:
                note = "follows from your earlier slip; the solution is still off"
            results.append(StepResult(i, text, status, note))
            finished = is_final(cur) and solset(cur) == want
        else:
            m = diagnose(prev_text, prev, cur)
            skill, desc = MISCONCEPTIONS[m]
            r = StepResult(i, text, "wrong", f"this line has a different solution from the line before: it looks like you {desc}", m, skill)
            results.append(r)
            first_error = first_error or r
            finished = False
        prev_text, prev = text, cur
    sol = want[1] if want[0] == "one" else None
    solved = first_error is None and finished
    return {
        "steps": [asdict(r) for r in results],
        "first_error": asdict(first_error) if first_error else None,
        "solved": solved,
        "unfinished": first_error is None and not finished,
        "solution": fmt(sol) if sol is not None else None,
    }
