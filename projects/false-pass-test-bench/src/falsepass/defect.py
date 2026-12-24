"""Turns a failing test into a defect report with the fewest steps that still fail."""
import ast
import copy

from .judge import evidence_id, judge_program, readings_of
from .module import Budget, TooMuchWork
from .script import Program, ScriptError, parse, run
from .systems import BUILDS, conforming


def _bodies(body: list[ast.stmt]):
    yield body
    for s in body:
        if isinstance(s, ast.For):
            yield from _bodies(s.body)


def _without(body: list[ast.stmt], which: int) -> list[ast.stmt] | None:
    """A copy with statement number `which` left out, or None past the end."""
    body = copy.deepcopy(body)
    for block in _bodies(body):
        if which < len(block):
            if len(block) == 1:
                return [] if block is body else body
            del block[which]
            return body
        which -= len(block)
    return None


def _text(body: list[ast.stmt]) -> str:
    return ast.unparse(ast.Module(body=body, type_ignores=[])) + "\n"


def _wait_of(s: ast.stmt) -> int | None:
    """The milliseconds of a plain `bench.wait(5)` or `bench.wait(ms=5)`."""
    if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and s.value.func.attr == "wait"):
        return None
    given = [*s.value.args, *(k.value for k in s.value.keywords)]
    return given[0].value if isinstance(given[0], ast.Constant) else None


def _joined_waits(body: list[ast.stmt]) -> list[ast.stmt]:
    joined: list[ast.stmt] = []
    for s in body:
        now, before = _wait_of(s), _wait_of(joined[-1]) if joined else None
        if now is not None and before is not None:
            joined[-1] = ast.parse(f"bench.wait({before + now})").body[0]
        else:
            joined.append(s)
    return joined


def shortest(program: Program, still_shows_it, budget: Budget) -> str:
    body, best = program.body, _text(program.body)
    which = 0
    try:
        while (candidate := _without(body, which)) is not None:
            text = _text(candidate) if candidate else ""
            if text and text != best and still_shows_it(parse(text)):
                body, best, which = candidate, text, 0
            else:
                which += 1
            budget.spend()
        joined = _text(_joined_waits(body))
        if still_shows_it(parse(joined)):
            best = joined
    except TooMuchWork:
        pass  # what is left is longer than it could be, and still fails
    return best


def report(ws: dict, tid: str, budget: Budget | None = None) -> dict:
    budget = budget or Budget()
    test = next((t for t in ws["tests"] if t["id"] == tid), None)
    if test is None:
        raise KeyError(tid)
    rid, build = test["requirement"], ws["build"]
    readings, problems = readings_of(ws)
    try:
        if rid in problems:
            raise ScriptError(problems[rid])
        program = parse(test["script"])
    except ScriptError as e:
        raise ValueError(f"No defect to report, the test cannot run: {e}") from None
    judged = judge_program(program, readings, rid, build, budget)
    if judged["verdict"] != "defect":
        raise ValueError(f"No defect to report from this test. {judged['reason']}")
    correct = [s.spec for s in conforming(readings.values(), readings[rid])]

    def still_shows_it(p: Program) -> bool:
        return run(p, BUILDS[build], budget).result == "fail" and all(
            run(p, spec, budget).result == "pass" for spec in correct)

    steps = shortest(program, still_shows_it, budget)
    seen = run(parse(steps), BUILDS[build])
    wanted = run(parse(steps), correct[0])
    text = next(r["text"] for r in ws["requirements"] if r["id"] == rid)
    title = f"{rid}: build {build} does not meet the requirement"
    evidence = evidence_id(text, test["script"], build)

    def log(outcome) -> str:
        return "\n".join(f"{t:>6} ms  {line}" for t, line in outcome.log)

    markdown = f"""# {title}

**Requirement {rid}:** {text}

**Read as:** {readings[rid].meaning}

**Build:** {build}
**Found by:** {tid}, evidence id {evidence}

## Steps to reproduce

```python
{steps.rstrip()}
```

## Observed on build {build}

Line {seen.line}: {seen.message}.

```
{log(seen)}
```

## Expected, from a system that meets the requirement

```
{log(wanted)}
```

The same steps pass on {len(correct)} systems that meet the requirement, so the test is not the cause.
"""
    return {"title": title, "steps": steps, "observed": f"Line {seen.line}: {seen.message}.", "log": seen.log,
            "expected_log": wanted.log, "markdown": markdown}
