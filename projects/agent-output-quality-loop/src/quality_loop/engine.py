from __future__ import annotations

from .checks import run_checks
from .tasks import RULES, TASKS, VERSIONS


def agent_write(task_id: str, rules: list[str]) -> str:
    t = TASKS[task_id]
    return t["careful"] if t["rule"] in rules else t["naive"]


def _run_case(source: str, entry: str, args: tuple, expect) -> tuple[bool, str]:
    ns: dict = {}
    try:
        exec(compile(source, "<agent>", "exec"), ns)  # noqa: S102 - source comes from this module's own templates
        got = ns[entry](*args)
    except Exception as e:
        return False, f"raised {type(e).__name__}"
    if expect == "sum":
        ok = isinstance(got, list) and all(isinstance(x, int) for x in got) and sum(got) == args[0]
    elif expect == "no-pan":
        ok = args[0] not in got and args[0][:-4] not in got
    else:
        ok = got == expect
    return ok, f"{entry}{args} -> {got!r}" + ("" if ok else f" (wanted {expect!r})")


def score_rules(rules: list[str]) -> dict:
    rows = []
    for tid, t in TASKS.items():
        src = agent_write(tid, rules)
        cases = [_run_case(src, t["entry"], a, e) for a, e in t["cases"]]
        findings = run_checks(src)
        passed = all(ok for ok, _ in cases) and not findings
        rows.append({
            "task": tid, "title": t["title"], "rule": t["rule"], "passed": passed,
            "cases_passed": sum(ok for ok, _ in cases), "cases_total": len(cases),
            "first_failure": next((m for ok, m in cases if not ok), None),
            "findings": findings, "source": src,
        })
    n = sum(r["passed"] for r in rows)
    return {"rules": rules, "passed": n, "total": len(rows), "score": round(100 * n / len(rows)), "tasks": rows}


def history() -> list[dict]:
    out = []
    for v in VERSIONS:
        s = score_rules(v["rules"])
        out.append({"id": v["id"], "note": v["note"], "rules": v["rules"], "passed": s["passed"], "total": s["total"], "score": s["score"]})
    return out


def propose(base_id: str, remove: list[str], add: list[str]) -> dict:
    base = next(v for v in VERSIONS if v["id"] == base_id)
    rules = [r for r in base["rules"] if r not in remove] + [r for r in add if r in RULES and r not in base["rules"]]
    before, after = score_rules(base["rules"]), score_rules(rules)
    lost = [a["task"] for b, a in zip(before["tasks"], after["tasks"], strict=True) if b["passed"] and not a["passed"]]
    gained = [a["task"] for b, a in zip(before["tasks"], after["tasks"], strict=True) if not b["passed"] and a["passed"]]
    shipped = not lost and after["score"] >= before["score"]
    if shipped:
        why = f"Score {before['score']} -> {after['score']}. No task that passed before now fails."
    else:
        why = f"{', '.join(lost)} passed before and fails now. Score {before['score']} -> {after['score']}."
    return {"base": base_id, "rules": rules, "before": before["score"], "after": after["score"], "gained": gained, "lost": lost, "shipped": shipped, "why": why}
