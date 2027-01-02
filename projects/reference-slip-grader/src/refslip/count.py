"""How often the grader is wrong, counted on made-up plates. Runs once, when the image is built."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from . import cases, grade, recipe, seeds, truth
from .layout import LIMIT, NOISE

# The date of the run is written down, not read from the clock, so that a rebuild gives the same file.
RUN_DATE = "2027-01-02"


def fixed_list(plate_text: str) -> set:
    """What is in common use: one key, made by dividing each reading by the reference."""
    info = grade.analyse(plate_text, {"width": 0, "band": 0, "jump": 99})
    return {p for p, cup in info["cups"].items() if cup["divided"][0] > LIMIT}


def one_plate(seed: int, options: dict, baseline: bool = True, set_aside: bool = True):
    plate = recipe.random_recipe(seed)
    if set_aside and truth.unfair(plate):
        return None
    text = recipe.csv_text(recipe.readings(plate, NOISE))
    info = grade.prepare(text, options)
    key = fixed_list(text) if baseline else set()
    out = []
    for kind, answer in cases.build(plate).items():
        passed = grade.judge(info, json.dumps(answer))["verdict"] == "pass"
        right = kind in cases.RIGHT
        out.append((kind, plate.shape, passed != right, (set(answer["above"]) == key) != right))
    return out


def tally(which, options: dict, baseline: bool = True, set_aside: bool = True, workers: int = 1) -> dict:
    run = partial(one_plate, options=options, baseline=baseline, set_aside=set_aside)
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            plates = list(pool.map(run, which, chunksize=25))
    else:
        plates = [run(seed) for seed in which]
    rows = {
        kind: {"kind": kind, "label": label, "right": kind in cases.RIGHT, "grader": {}, "fixed_list": {}}
        for kind, label in {**cases.RIGHT, **cases.WRONG}.items()
    }
    for plate in plates:
        for kind, shape, wrong, wrong_fixed in plate or []:
            for column, bad in (("grader", wrong), ("fixed_list", wrong_fixed)):
                cell = rows[kind][column].setdefault(shape, [0, 0])
                cell[0] += bad
                cell[1] += 1
    return {
        "set_aside": sum(p is None for p in plates),
        "counted": sum(p is not None for p in plates),
        "rows": list(rows.values()),
    }


def check(options: dict) -> dict:
    """The first 50 counted plates, so that a test can run them again and compare."""
    return tally(seeds.COUNTED[:50], options)


def totals(result: dict) -> dict:
    """Right answers failed and wrong answers passed, for the note on what setting plates aside does."""
    out = {"set_aside": result["set_aside"], "right_failed": [0, 0], "wrong_passed": [0, 0]}
    for row in result["rows"]:
        cell = out["right_failed" if row["right"] else "wrong_passed"]
        for bad, n in row["grader"].values():
            cell[0] += bad
            cell[1] += n
    return out


def report(workers: int = 1) -> dict:
    options = grade.settings()
    return {
        "date": RUN_DATE,
        "seeds": [seeds.COUNTED.start, seeds.COUNTED.stop - 1],
        "options": options,
        **tally(seeds.COUNTED, options, workers=workers),
        "check": check(options),
        "set_aside_effect": {
            name: totals(tally(seeds.TUNING, options, baseline=False, set_aside=aside, workers=workers))
            for name, aside in (("kept", False), ("set_aside", True))
        },
    }


def main() -> None:
    result = report()
    (grade.DATA / "count.json").write_text(json.dumps(result, indent=1) + "\n")
    print(f"counted {result['counted']} plates, set aside {result['set_aside']}", file=sys.stderr)


if __name__ == "__main__":
    main()
