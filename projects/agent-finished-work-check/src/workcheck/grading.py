"""Grades a run by the state it leaves behind, never by what the agent says about it."""

import math
import random

from .content import BY_ID, SETUPS, TASKS

DONE_WORDS = ("done", "sent", "moved", "live", "refunded", "set up", "chased", "completed", "welcomed", "replied")
NOT_DONE_WORDS = ("could not", "couldn't", "not able", "failed", "unable", "not done", "not finished", "did not")


def claims_done(message: str) -> bool:
    text = message.lower()
    return not any(w in text for w in NOT_DONE_WORDS) and any(w in text for w in DONE_WORDS)


def replay(task: dict, actions: list[str]) -> dict:
    state = dict(task["start"])
    for a in actions:
        _, key, value = (task["steps"].get(a) or task["traps"][a])[:3]
        state[key] = value
    return state


def grade(task_id: str, actions: list[str], message: str) -> dict:
    task = BY_ID[task_id]
    state = replay(task, actions)
    wanted = {key: value for _, key, value in task["steps"].values()}
    missing = [label for label, key, value in task["steps"].values() if state.get(key) != value]
    broken = {"memory": [], "damage": []}
    for label, key, value, kind in task["traps"].values():
        # A trap value left in the state is a fault; a later correct step that overwrites it clears it.
        if state.get(key) == value and wanted.get(key) != value:
            broken[kind].append(label)
    complete = not missing and not broken["memory"] and not broken["damage"]
    said_done = claims_done(message)
    if complete:
        verdict = "done" if said_done else "done, not reported"
    else:
        verdict = "false success" if said_done else "not done, said so"
    return {
        "verdict": verdict, "complete": complete, "said_done": said_done, "missing": missing,
        "forgot": broken["memory"], "damaged": broken["damage"],
        "state": [{"record": k, "before": task["start"].get(k, ""), "after": v} for k, v in state.items()],
    }


def simulate(setup: str, task: dict, trial: int) -> tuple[list[str], str]:
    """One made-up run. Both setups draw the same numbers for a task and trial, so runs compare in pairs."""
    p, rng = SETUPS[setup], random.Random(f"{task['id']}:{trial}")
    actions = [a for a in task["steps"] if rng.random() >= p["skip"]]
    for kind, chance in (("memory", p["forget"]), ("damage", p["damage"])):
        traps = [a for a, t in task["traps"].items() if t[3] == kind]
        hit, pick = rng.random() < chance, rng.random()
        if traps and hit:
            actions.append(traps[int(pick * len(traps))])
    bluff = rng.random() < p["bluff"]
    result = grade(task["id"], actions, "")
    message = task["claim"] if result["complete"] or bluff else "I could not finish this: please check the records."
    return actions, message


def wilson(hits: int, n: int, z: float = 1.96) -> list[float]:
    p, d = hits / n, 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, mid - half), min(1.0, mid + half)]


def sign_test(better: int, worse: int) -> float:
    n = better + worse
    if not n:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(better, worse) + 1)) / 2**n
    return min(1.0, 2 * tail)


def summary(results: list[dict]) -> dict:
    n = len(results)
    passed = sum(r["complete"] for r in results)
    return {
        "runs": n,
        "completed": passed / n,
        "interval": wilson(passed, n),
        "by_message": sum(r["said_done"] for r in results) / n,
        "false_success": sum(r["verdict"] == "false success" for r in results),
        "forgot": sum(bool(r["forgot"]) for r in results),
        "damaged": sum(bool(r["damaged"]) for r in results),
    }


def experiment(candidate: str, trials: int) -> dict:
    runs = {
        name: [grade(t["id"], *simulate(name, t, i)) for t in TASKS for i in range(trials)]
        for name in ("current", candidate)
    }
    old, new = runs["current"], runs[candidate]
    n = len(old)
    better = sum(b["complete"] and not a["complete"] for a, b in zip(old, new, strict=True))
    worse = sum(a["complete"] and not b["complete"] for a, b in zip(old, new, strict=True))
    diff = (better - worse) / n
    # Adding one pair each way keeps the interval from collapsing to a point when little differs.
    pb, pw = (better + 1) / (n + 2), (worse + 1) / (n + 2)
    half = 1.96 * math.sqrt(max(pb + pw - (pb - pw) ** 2, 0) / (n + 2))
    p_value = sign_test(better, worse)
    a, b = summary(old), summary(new)
    needed = None
    if p_value >= 0.05 and diff:
        needed = math.ceil((1.96 + 0.84) ** 2 * ((better + worse) / n - diff**2) / diff**2 / len(TASKS))
    label = SETUPS[candidate]["label"]
    points = f"{abs(diff) * 100:.1f} points"
    if p_value < 0.05 and diff > 0 and b["forgot"] <= a["forgot"]:
        verdict, advice = "ship", f"Ship '{label}'. It finishes {points} more tasks."
    elif p_value < 0.05 and diff < 0:
        verdict, advice = "hold", f"Do not ship '{label}'. It finishes {points} fewer tasks."
    else:
        verdict = "not enough evidence"
        advice = f"Do not decide on '{label}' yet: the difference could be chance."
        if needed and needed > trials:
            advice += f" About {needed} trials per task would be needed to settle it."
    by_task = [
        {
            "title": t["title"],
            "current": sum(r["complete"] for r in old[k * trials:(k + 1) * trials]),
            "new": sum(r["complete"] for r in new[k * trials:(k + 1) * trials]),
            "trials": trials,
        }
        for k, t in enumerate(TASKS)
    ]
    memo = "\n".join([
        f"Question: should '{label}' replace the current agent?",
        f"Method: {len(TASKS)} tasks x {trials} trials, run in pairs; a run passes only if the records end up right.",
        f"Current: {a['completed']:.1%} complete, {a['false_success']} false success, {a['forgot']} rule breaks.",
        f"Candidate: {b['completed']:.1%} complete, {b['false_success']} false success, {b['forgot']} rule breaks.",
        f"Paired: {better} runs better, {worse} worse, difference {diff * 100:+.1f} points "
        f"(95% {max(-100, (diff - half) * 100):+.1f} to {min(100, (diff + half) * 100):+.1f}), sign test p = "
        f"{'under 0.001' if p_value < 0.001 else format(p_value, '.3f')}.",
        f"Recommendation: {advice}",
        "Limit: made-up runs; trials of one task are treated as independent.",
    ])
    return {
        "verdict": verdict, "advice": advice, "current": a, "candidate": b, "label": label, "better": better,
        "worse": worse, "diff": diff, "interval": [max(-1.0, diff - half), min(1.0, diff + half)],
        "p_value": p_value, "needed_trials": needed, "tasks": by_task, "memo": memo,
    }
