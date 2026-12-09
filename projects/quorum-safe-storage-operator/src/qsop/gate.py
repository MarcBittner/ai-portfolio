"""The safety gate and the search for the shortest safe plan."""
from collections import deque
from functools import cache

from qsop.drills import DRILLS
from qsop.world import (
    NODES,
    SITE_VERBS,
    SITES,
    VERBS,
    State,
    apply,
    converged,
    has_quorum,
    parse_action,
    write_traffic,
)

MAX_STEPS = 14


def check(state: State, steps: list[str]) -> dict:
    """Run a plan on a copy of the state; stop at the first step that is not safe."""
    rows, s = [], state
    for text in steps[:MAX_STEPS]:
        action = parse_action(text)
        if action is None:
            rows.append({"step": text, "ok": False, "kind": "unknown-action",
                         "why": "not one of the operator's typed actions"})
            break
        out, bad = apply(s, *action)
        if bad:
            rows.append({"step": text, "ok": False, "kind": bad[0].kind, "why": "; ".join(v.why for v in bad)})
            break
        s = write_traffic(out)
        rows.append({"step": text, "ok": True, "kind": "safe",
                     "why": f"quorum {'held' if has_quorum(s) else 'not yet restored'}, writes acked {s.acked}"})
    safe = bool(rows) and all(r["ok"] for r in rows)
    return {"rows": rows, "safe": safe, "recovered": safe and converged(s), "state": s}


def actions():
    for verb in VERBS:
        for arg in (SITES if verb in SITE_VERBS else NODES):
            yield verb, arg


def search(state: State, max_depth: int = 10) -> list[str] | None:
    """Breadth-first over typed actions, expanding only steps the gate accepts: shortest safe plan."""
    queue, seen = deque([(state, [])]), {state}
    while queue:
        s, plan = queue.popleft()
        if converged(s):
            return plan
        if len(plan) >= max_depth:
            continue
        for verb, arg in actions():
            out, bad = apply(s, verb, arg)
            # no write traffic here, so equal states dedupe; check() replays the plan with writes
            if bad or out in seen:
                continue
            seen.add(out)
            queue.append((out, [*plan, f"{verb} {arg}"]))
    return None


@cache
def reference_plan(drill_id: str) -> tuple[str, ...] | None:
    plan = search(DRILLS[drill_id].state)
    return None if plan is None else tuple(plan)
