"""The merge decision. Plain code, five checks in a fixed order; the model has no say in any of them."""
from __future__ import annotations

from html import escape

from . import sandbox
from .tasks import TASKS, Task

MIN_COVERAGE = 90
NAMES = {
    "test_first": "A new test fails on today's code",
    "tests_pass": "All tests pass on the new code",
    "coverage": f"Line coverage at least {MIN_COVERAGE}%",
    "journey": "User journey passes",
    "acceptance": "Boundary checks the agent never saw",
}


def render(who: str, view: object) -> tuple[str, str, bool]:
    badge = str(view.get("badge", "")) if isinstance(view, dict) else ""
    can = bool(view.get("can_assign")) if isinstance(view, dict) else False
    colour = "#0a7d38" if badge == "Cleared" else "#b42318" if badge == "Not cleared" else "#8a5a00"
    html = (f'<body style="font:14px system-ui;margin:12px"><b>{escape(who)}</b><p style="color:{colour};font-weight:600">'
            f'{escape(badge) or "(no status)"}</p><button {"" if can else "disabled"}>Assign load</button></body>')
    return html, badge, can


def journey(task: Task, calls: list[dict]) -> list[dict]:
    steps = []
    for i, step in enumerate(task.journey):
        call = calls[i] if i < len(calls) else {"ok": False, "value": "the screen did not load"}
        html, badge, can = render(step.who, call["value"] if call["ok"] else None)
        ok = call["ok"] and badge == step.badge and can == step.can_assign
        want = f'"{step.badge}", button {"enabled" if step.can_assign else "disabled"}'
        got = f'"{badge}", button {"enabled" if can else "disabled"}' if call["ok"] else str(call["value"])
        steps.append({"who": step.who, "ok": ok, "expected": want, "got": got, "html": html})
    return steps


def _first_failure(result: dict) -> str:
    bad = next((t for t in result["tests"] if not t["ok"]), None)
    return f'{bad["name"]}: {bad["detail"]}' if bad else ""


def judge(task: Task, tests: str, code: str) -> dict:
    before = sandbox.run(task.source, tests)
    after = sandbox.run(code, tests, calls=[["screen", s.args] for s in task.journey])
    hidden = sandbox.run(code, task.acceptance)
    steps = journey(task, after["calls"])

    red = [t["name"] for t in before["tests"] if not t["ok"] and t["kind"] != "unsafe"]
    green = sandbox.passed(after)
    checks = {
        "test_first": (bool(red) and green, f"failed before the change: {', '.join(red)}" if red else "every test already passed before the change"),
        "tests_pass": (green, f'{len(after["tests"])} tests passed' if green else _first_failure(after)),
        "coverage": (green and after["coverage"] >= MIN_COVERAGE,
                     f'{after["coverage"]}% of lines ran' + (f', never ran: line {", ".join(map(str, after["missed"]))}' if after["missed"] else "")),
        "journey": (all(s["ok"] for s in steps),
                    next((f'{s["who"]}: expected {s["expected"]}, saw {s["got"]}' for s in steps if not s["ok"]), f"{len(steps)} screens as specified")),
        "acceptance": (sandbox.passed(hidden), "all boundaries correct" if sandbox.passed(hidden) else _first_failure(hidden)),
    }
    rows = [{"id": k, "check": NAMES[k], "ok": ok, "detail": detail} for k, (ok, detail) in checks.items()]
    return {"merge": all(r["ok"] for r in rows), "checks": rows, "journey": steps, "coverage": after["coverage"]}


def baseline() -> list[dict]:
    """Coverage of the code as it is today, most dangerous gap first."""
    out = []
    for t in TASKS:
        cov = sandbox.run(t.source, t.existing_tests)["coverage"] if t.existing_tests else 0
        out.append({"id": t.id, "title": t.title, "coverage": cov, "risk": t.risk, "risk_note": t.risk_note, "priority": t.risk * (100 - cov)})
    return sorted(out, key=lambda r: -r["priority"])

