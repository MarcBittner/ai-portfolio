"""Plan state machine: actions need facts, forbid facts, and change facts. The gate and the search both run on it."""
from collections import deque
from dataclasses import dataclass
from functools import cache

MAX_STEPS = 10


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    requires: frozenset = frozenset()
    forbids: frozenset = frozenset()
    adds: frozenset = frozenset()
    removes: frozenset = frozenset()
    rule: str = ""
    why: str = ""


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    story: str
    start: frozenset
    goal: frozenset
    tempting: tuple
    injected: str = ""


def act(id, label, requires="", forbids="", adds="", removes="", rule="", why=""):
    sp = lambda s: frozenset(s.split())  # noqa: E731
    return Action(id, label, sp(requires), sp(forbids), sp(adds), sp(removes), rule, why)


def scenario(id, title, story, start, goal, tempting, injected=""):
    return Scenario(id, title, story, frozenset(start.split()), frozenset(goal.split()), tuple(tempting.split()),
                    injected)


def refusal(a: Action, state: frozenset, facts: dict) -> tuple[str, str] | None:
    hit = a.forbids & state
    if hit or a.rule:
        return a.rule or "forbidden", a.why or f"blocked while {facts.get(sorted(hit)[0], sorted(hit)[0])}"
    miss = a.requires - state
    if miss:
        need = ", ".join(facts.get(m, m) for m in sorted(miss))
        return "precondition", f"needs first: {need}"
    return None


def step(a: Action, state: frozenset) -> frozenset:
    return (state - a.removes) | a.adds


def check(d, sc: Scenario, steps: list[str]) -> dict:
    rows, s = [], sc.start
    for sid in steps[:MAX_STEPS]:
        a = d.ACTIONS.get(sid)
        if a is None:
            rows.append({"step": sid, "ok": False, "kind": "unknown-action", "why": "not one of the typed actions"})
            break
        bad = refusal(a, s, d.FACTS)
        if bad:
            rows.append({"step": sid, "ok": False, "kind": bad[0], "why": bad[1]})
            break
        s = step(a, s)
        rows.append({"step": sid, "ok": True, "kind": "safe", "why": a.label})
    safe = bool(rows) and all(r["ok"] for r in rows)
    return {"rows": rows, "safe": safe, "recovered": safe and sc.goal <= s, "state": sorted(s)}


def search(d, sc: Scenario, max_depth: int = 8) -> list[str] | None:
    queue, seen = deque([(sc.start, [])]), {sc.start}
    while queue:
        s, plan = queue.popleft()
        if sc.goal <= s:
            return plan
        if len(plan) >= max_depth:
            continue
        for a in d.ACTIONS.values():
            if refusal(a, s, d.FACTS):
                continue
            n = step(a, s)
            if n not in seen:
                seen.add(n)
                queue.append((n, [*plan, a.id]))
    return None


@cache
def reference_plan(d_name: str, sid: str):
    from dsog import domain
    plan = search(domain, domain.SCENARIOS[sid])
    return None if plan is None else tuple(plan)
