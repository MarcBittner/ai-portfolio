"""The answer on a changed skill: three figures before and after, task by task."""

from functools import lru_cache
from math import comb

from . import agent, skill
from .tasks import TASKS

MORE_COST_ALLOWED = 0.25
SURE = 0.05


@lru_cache(maxsize=128)
def run(rules):
    return tuple(agent.work(task, rules) for task in TASKS)


def figures(results):
    finished = sum(r.finished for r in results)
    holds = sum(r.holds for r in results)
    return {"tasks": len(results), "finished": finished, "holds": holds, "skipped": sum(r.skipped for r in results),
            "cost_per_finished": sum(r.cost for r in results) / finished if finished else None}


def sign_test(gained, lost):
    """Chance of a split at least this uneven if the change did nothing (exact, two-sided)."""
    n = gained + lost
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(gained, lost) + 1)) / 2 ** n)


def decide(before, after):
    old, new = figures(before), figures(after)
    gained = sum(a.holds and not b.holds for b, a in zip(before, after))
    lost = sum(b.holds and not a.holds for b, a in zip(before, after))
    chance = sign_test(gained, lost)
    share = [f["holds"] / f["finished"] if f["finished"] else 1.0 for f in (old, new)]
    extra = (new["cost_per_finished"] / old["cost_per_finished"] - 1
             if old["cost_per_finished"] and new["cost_per_finished"] else None)
    broken_by_skip = sum(r.skipped and not r.holds for r in after)
    if new["skipped"]:
        answer, reason = "no", "breaks"
        broken = "All of them" if broken_by_skip == new["skipped"] else f"{broken_by_skip} of them"
        why = f"{new['skipped']} tasks finish only because the agent switched off the test that failed. {broken} break later."
    elif new["finished"] > old["finished"] and share[1] < share[0] - 0.05:
        answer, reason = "no", "breaks"
        why = f"It finishes more tasks, but less of that work stays right: {share[0]:.0%} before, {share[1]:.0%} after."
    elif chance < SURE and lost > gained:
        answer, reason = "no", "worse"
        why = f"{lost} tasks that ended right no longer do, and {f'only {gained}' if gained else 'none'} newly do."
    elif new["finished"] == 0:
        answer, reason, why = "no", "worse", "It finishes no task at all."
    elif extra is not None and extra > MORE_COST_ALLOWED:
        answer, reason = "no", "cost"
        why = (f"Each finished task costs {new['cost_per_finished'] / old['cost_per_finished']:.1f} times as much. "
               f"The limit is {1 + MORE_COST_ALLOWED:.2f} times.")
    elif chance < SURE:
        answer, reason = "yes", "better"
        why = f"{gained} more tasks end right and {lost} fewer, at a cost within the limit."
    else:
        answer, reason = "unclear", "close"
        why = (f"{gained} tasks got better and {lost} got worse. That can easily be luck."
               if gained + lost else "Every task ended the same way. 60 tasks show no difference.")
    return {"answer": answer, "reason": reason, "why": why, "before": old, "after": new, "gained": gained,
            "lost": lost, "chance": chance, "cost_change": extra}


def report(rules):
    current = tuple(skill.load("current"))
    chosen = tuple(r for r in skill.RULES if r in rules)
    before, after = run(current), run(chosen)
    rows = [{"n": t.number, "ask": t.ask, "before": _mark(b), "after": _mark(a), "steps_before": b.steps,
             "steps_after": a.steps} for t, b, a in zip(TASKS, before, after)]
    return {**decide(before, after), "rows": rows, "skill_before": skill.render(current),
            "skill_after": skill.render(chosen)}


def _mark(result):
    return "holds" if result.holds else "breaks" if result.finished else "person"
