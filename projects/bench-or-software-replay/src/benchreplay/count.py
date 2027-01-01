"""How often the answer is right, what the rerun rule would have done, and the weekend.

Bench time per run is made up: half an hour.
"""

import random
from functools import lru_cache

from . import generator, prepared, replay

HOURS_PER_RUN = 0.5
RERUNS = 3
TRUTHS = ("some", "every", "bench", "both", "recorder")
ANSWERS = ("some", "every", "bench", "both", "cannot")
SOFTWARE = ("some", "every", "both")


def reruns_until_green(made, rnd) -> tuple[int, bool]:
    """(reruns used, came back green) under: run it again up to three times, green once is fine."""
    for i in range(1, RERUNS + 1):
        if not generator.rerun(made, rnd):
            return i, True
    return RERUNS, False


def score(truths: list[str], answers: list[str]) -> dict:
    table = {t: dict.fromkeys(ANSWERS, 0) for t in TRUTHS}
    for t, a in zip(truths, answers):
        table[t][a] += 1
    right = sum(a == ("cannot" if t == "recorder" else t) for t, a in zip(truths, answers))
    wrong = [(i, t, a) for i, (t, a) in enumerate(zip(truths, answers)) if a != t and a != "cannot"]
    return {
        "runs": len(truths),
        "table": table,
        "right": right,
        "no_answer": len(truths) - right - len(wrong),
        "wrong": wrong,
        "software_blamed_on_bench": sum(t in SOFTWARE and a == "bench" for t, a in zip(truths, answers)),
    }


@lru_cache(maxsize=1)
def trial() -> dict:
    made = generator.make()
    verdicts = [replay.check(m.raw) for m in made]
    result = score([m.truth for m in made], [v.answer for v in verdicts])
    result["wrong"] = [
        {"build": made[i].setup.build, "moment_ms": made[i].setup.cut_in_cycle_us / 1000, "true": t, "answer": a}
        for i, t, a in result["wrong"]
    ]
    rnd = random.Random(99)
    reran = [reruns_until_green(m, rnd) for m in made]
    software = [green for m, (_, green) in zip(made, reran) if m.truth in SOFTWARE]
    bench_only = [green for m, (_, green) in zip(made, reran) if m.truth == "bench"]
    lost = [green for m, (_, green) in zip(made, reran) if m.truth == "recorder"]
    result["rerun"] = {
        "software_faults": len(software),
        "software_waved_through": sum(software),
        "hours": sum(n for n, _ in reran) * HOURS_PER_RUN,
        "bench_runs": len(bench_only),
        "bench_cleared": sum(bench_only),
        "lost_runs": len(lost),
        "lost_cleared": sum(lost),
    }
    result["replay_hours"] = sum(v.answer == "cannot" for v in verdicts) * HOURS_PER_RUN
    return result


def weekend_runs() -> list:
    """24 red runs: the eight on the page and sixteen more, with one slow switch on bench 2."""
    rnd = random.Random(1)
    runs = []
    for run in prepared.RUNS:
        setup = run.setup
        persists = setup.fault.slow_ab_us > 0 or setup.fault.b_clock_us > 0
        runs.append(generator.Made(setup, prepared.recording_of(run.key), "", persists))
    switch = generator.bench.Fault(slow_ab_us=4600)
    for _ in range(5):
        made = generator.make_one("bench", rnd, bench_no=2, fault=switch)
        made.persists = True
        runs.append(made)
    for kind in ("bench", "bench", "bench", "software", "software", "software", "every", "every", "both", "recorder", "software"):
        runs.append(generator.make_one(kind, rnd))
    return runs


@lru_cache(maxsize=1)
def weekend() -> dict:
    rnd = random.Random(7)
    groups = {}
    runs = weekend_runs()
    for made in runs:
        verdict = replay.check(made.raw)
        used, _ = reruns_until_green(made, rnd)
        if verdict.answer == "bench":
            first = verdict.out_of_limits[0]
            key = ("bench", first.part, first.bench_no)
        else:
            key = ({"cannot": "cannot"}.get(verdict.answer, "software" if verdict.answer != "both" else "both"), "", 0)
        group = groups.setdefault(key, {"kind": key[0], "part": key[1], "bench_no": key[2], "runs": 0, "hours": 0.0})
        group["runs"] += 1
        group["hours"] += (1 + used) * HOURS_PER_RUN
    parts = sorted(groups.values(), key=lambda g: (g["kind"] != "bench", -g["hours"], g["part"], g["bench_no"]))
    bench_parts = [p for p in parts if p["kind"] == "bench"]
    return {
        "runs": len(runs),
        "hours": sum(p["hours"] for p in parts),
        "bench_runs": sum(p["runs"] for p in bench_parts),
        "top": bench_parts[0] if bench_parts else None,
        "parts": parts,
    }
