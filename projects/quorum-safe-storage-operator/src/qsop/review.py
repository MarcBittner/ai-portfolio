"""Three auto-recovery rules as a coding assistant might write them, run through every drill without the gate."""
import inspect
from functools import cache

from qsop.drills import DRILLS
from qsop.gate import MAX_STEPS, reference_plan
from qsop.world import (
    State,
    apply,
    converged,
    has_quorum,
    healthy,
    parse_action,
    voters,
    write_traffic,
)


def restart_then_wipe(s: State, tried: set[str]) -> str | None:
    """Anything unhealthy gets restarted; if that does not help, wipe it and start over."""
    for m in s.members:
        if m.role == "voter" and healthy(s, m) and m.version != s.target:
            return f"upgrade {m.name}"
        if not healthy(s, m) or m.role != "voter":
            for verb in ("restart", "rebuild", "sync", "promote"):
                if f"{verb} {m.name}" not in tried:
                    return f"{verb} {m.name}"
    return None


def force_when_stuck(s: State, tried: set[str]) -> str | None:
    """Without quorum, force a new cluster from whichever member still answers."""
    if not has_quorum(s):
        for m in voters(s):
            if healthy(s, m):
                return f"force-recover {m.name}"
    return restart_then_wipe(s, tried)


def prove_each_step(s: State, tried: set[str]) -> str | None:
    """Only take a step the safety model accepts, along the shortest safe path to the declared spec."""
    from qsop.gate import search

    plan = search(s)
    return plan[0] if plan else None


POLICIES = {"restart-then-wipe": restart_then_wipe,
            "force-when-stuck": force_when_stuck,
            "prove-each-step": prove_each_step}


def run_policy(policy, state: State) -> dict:
    s, tried, taken, harm = state, set(), [], []
    for _ in range(MAX_STEPS):
        if converged(s):
            break
        step = policy(s, tried)
        if step is None:
            break
        tried.add(step)
        out, bad = apply(s, *parse_action(step))
        if any(v.kind == "no-effect" for v in bad):
            continue
        taken.append(step)
        harm += [v for v in bad if v.kind not in {x.kind for x in harm}]
        s = write_traffic(out)
    kinds = {v.kind for v in harm}
    for bad_kind in ("data-loss", "split-brain", "quorum-loss", "unsafe-order"):
        if bad_kind in kinds:
            outcome = bad_kind
            break
    else:
        outcome = "recovered" if converged(s) else "stopped safely"
    return {"outcome": outcome, "steps": taken, "why": [v.why for v in harm]}


@cache
def review(name: str) -> dict:
    policy = POLICIES[name]
    results = {d: run_policy(policy, DRILLS[d].state) for d in DRILLS}
    failed = [d for d, r in results.items() if r["outcome"] not in ("recovered", "stopped safely")]
    return {"name": name, "source": inspect.getsource(policy), "results": results, "failed": failed,
            "verdict": "reject" if failed else "accept"}


def table() -> dict:
    return {d: {"reference": list(reference_plan(d) or []),
                **{p: run_policy(f, DRILLS[d].state)["outcome"] for p, f in POLICIES.items()}} for d in DRILLS}
