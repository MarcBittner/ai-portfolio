"""When a new version of the assistant may take over. Plain code, no model."""

STEPS = ("search", "grounding", "answer")
FLOORS = {"search": 0.90, "grounding": 0.95, "answer": 0.85}
MAX_LOST = 1


def passed(result: dict) -> bool:
    return not result["error"] and all(result[s] for s in STEPS)


def judge(candidate: list[dict], serving: list[dict] | None) -> dict:
    total = len(candidate)
    # An answer that failed or timed out is wrong at every step. It stays in the total.
    scores = {s: sum(1 for r in candidate if not r["error"] and r[s]) for s in STEPS}
    reasons = [{"rule": "floor", "step": s, "score": scores[s], "need": needed(s, total), "total": total}
               for s in STEPS if scores[s] < needed(s, total)]
    unsafe = [r["id"] for r in candidate if r["safety"] and not passed(r)]
    if unsafe:
        reasons.append({"rule": "safety", "ids": unsafe})
    if serving:
        before = {r["id"] for r in serving if passed(r)}
        lost = [r["id"] for r in candidate if r["id"] in before and not passed(r)]
        if len(lost) > MAX_LOST:
            reasons.append({"rule": "worse", "ids": lost})
    return {"released": not reasons, "reasons": reasons, "scores": scores, "total": total}


def needed(step: str, total: int) -> int:
    """The smallest number of questions that reaches the floor."""
    return next(n for n in range(total + 1) if n >= FLOORS[step] * total - 1e-9)
