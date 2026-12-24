"""Checks a map and a set of answers that somebody brought. Used by the command and by the upload form."""
import random
import time

from . import judge
from .answers import write
from .library import sample_answers, sample_map
from .models import VERDICTS, Answer, AppMap, Goal, Step
from .replay import replay, visible
from .search import LIMIT
from .service import summary

BUDGET = 5_000_000


def check(new: AppMap, answers: list[Answer], old: AppMap | None = None, limit: int = LIMIT,
          budget: int = BUDGET) -> dict:
    rows, spent = [], 0.0
    # One answer can cost three searches for each kind of customer: verdict, repair, refused shorter route.
    searches = 3 * len(new.combinations())
    for a in answers:
        allowed = min(limit, max(budget, 0) // searches)
        started = time.perf_counter()
        j = judge.judge(a, new, allowed)
        spent += time.perf_counter() - started
        fixed = judge.repair(a, new, allowed) if j.verdict not in ("works", "not-checked") else None
        budget -= j.states_visited + (2 * fixed.states_visited if fixed else 0)
        rows.append({
            "id": a.id, "title": a.title, "verdict": j.verdict, "depends_on": j.depends_on,
            "explanation": j.explanation, "customers": [{"facts": r.facts, "verdict": r.verdict} for r in j.runs],
            "before": judge.judge(a, old, allowed).verdict if old else None,
            "words_only_missing": judge.words_only(a, new),
            "steps_without_control": [s.number for s in a.steps if not s.control],
            "repair": {"message": fixed.message, "controls": fixed.controls, "states_visited": fixed.states_visited,
                       "refused": fixed.refused and fixed.refused.model_dump(),
                       "markdown": write(fixed.answer) if fixed.answer else ""} if fixed else None})
    rows.sort(key=lambda r: (VERDICTS.index(r["verdict"]), r["id"]))
    return {"app": new.app, "build": new.build, "map_hash": new.digest(),
            "elapsed_ms": round(spent * 1000, 1), "summary": summary(rows), "answers": rows}


def failing(report: dict, verdicts: set[str]) -> list[str]:
    """Ids that should stop a release: the verdict is listed, or it is for at least one kind of customer."""
    return [r["id"] for r in report["answers"]
            if r["verdict"] in verdicts or any(c["verdict"] in verdicts for c in r["customers"])]


def generated(count: int, seed: int = 7) -> list[Answer]:
    """Random walks on the first sample build. Each one is an answer that worked there."""
    m, pick, out = sample_map("8.3.0"), random.Random(seed), []
    start = {k: v.start for k, v in m.state.items()}
    while len(out) < count:
        screen, values, taps = m.start, dict(start), []
        for _ in range(pick.randint(1, 4)):
            choices = [c for c in visible(m, screen, values, {}) if c.kind != "text" and c.label != "Home"]
            c = pick.choice(choices or [c for c in visible(m, screen, values, {}) if c.kind != "text"])
            taps.append(c.label)
            values.update(c.sets)
            if c.toggles:
                low, high = m.state[c.toggles].values
                values[c.toggles] = high if values[c.toggles] == low else low
            screen = c.leads_to or screen
        changed = [k for k in values if values[k] != start[k]]
        goal = Goal(kind="state", name=changed[-1], value=values[changed[-1]]) if changed else Goal(
            kind="screen", name=screen)
        a = Answer(id=f"G-{len(out) + 1:05}", title=f"Generated {len(out) + 1}", goal=goal, may_change=changed[:-1],
                   steps=[Step(number=n, text=f"Tap **{t}**.", control=t) for n, t in enumerate(taps, 1)])
        if screen != m.start and replay(a, m, {}).outcome == "reached":
            out.append(a)
    return out


def bench(count: int = 5000) -> dict:
    m = sample_map("8.4.0")
    result = {}
    for name, answers in (("sample", sample_answers()), ("generated", generated(count))):
        started = time.perf_counter()
        judged = [judge.judge(a, m) for a in answers]
        elapsed = (time.perf_counter() - started) * 1000
        result[name] = {"answers": len(answers), "replays": sum(len(j.runs) for j in judged),
                        "elapsed_ms": round(elapsed), "searched": sum(j.states_visited > 0 for j in judged)}
    return result
