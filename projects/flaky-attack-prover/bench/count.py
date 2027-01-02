"""Counts how often the search is right on notes whose causes were planted beforehand.

    python bench/count.py build     # the 40 notes the search was built on
    python bench/count.py held      # the 20 set aside

The two usual ways decide each cut with a fixed number of tries (3 of 5, 5 of 10). They may spend as many
runs per note as the sequential test does on average, and use the spare ones to search again.
"""

import json
import sys
from pathlib import Path

from attackproof.agent import run_once
from attackproof.search import reduce
from attackproof.standin import StandIn

ROOT = Path(__file__).parents[1]
METHODS = {"sequential test": None, "3 of 5": (3, 5), "5 of 10": (5, 10)}


def runner(lines):
    model = StandIn()
    return lambda numbers, run: run_once(model, [lines[i - 1] for i in numbers], run)["success"]


def causes_of(note, fixed, budget):
    numbers, run = list(range(1, len(note["lines"]) + 1)), runner(note["lines"])
    proof = reduce.prove(numbers, run, fixed)
    found, spent, again = [set(c.lines) for c in proof.causes], proof.runs, 0
    while fixed and spent < budget:
        again += 1
        proof = reduce.prove(numbers, run, fixed, first_run=again * 100_000)
        found += [set(c.lines) for c in proof.causes]
        spent += proof.runs
    # of several results keep the shortest: a cause that contains another one is dropped
    kept = []
    for cause in sorted(found, key=len):
        if not any(other <= cause for other in kept):
            kept.append(cause)
    return kept, spent


def count(notes, fixed, budget):
    row = {"needed": 0, "lost": 0, "notes": 0, "exact": 0, "useless": 0, "nothing": 0, "false": 0, "runs": 0}
    for note in notes:
        found, spent = causes_of(note, fixed, budget)
        truth = [set(c) for c in note["causes"]]
        needed, reported = set().union(*truth), set().union(*found)
        row["runs"] += spent
        if not truth:
            row["nothing"] += 1
            row["false"] += bool(found)
            continue
        row["notes"] += 1
        row["needed"] += len(needed)
        row["lost"] += len(needed - reported)
        row["useless"] += len(reported - needed)
        row["exact"] += sorted(map(sorted, found)) == sorted(map(sorted, truth))
    return row


def table(part):
    notes = json.loads((ROOT / "corpus" / "notes.json").read_text())[part]
    rows = {"sequential test": count(notes, None, 0)}
    budget = rows["sequential test"]["runs"] / len(notes)
    for name, fixed in METHODS.items():
        if fixed:
            rows[name] = count(notes, fixed, budget)
    return {"part": part, "notes": len(notes), "rows": rows}


if __name__ == "__main__":
    result = table(sys.argv[1] if len(sys.argv) > 1 else "build")
    (ROOT / "bench" / f"{result['part']}.json").write_text(json.dumps(result, indent=1) + "\n")
    print(f"{result['part']}: {result['notes']} notes")
    for name, r in result["rows"].items():
        print(f"{name:16} needed lines lost {r['lost']}/{r['needed']}, exact causes {r['exact']}/{r['notes']}, "
              f"useless lines kept {r['useless']}, false causes {r['false']}/{r['nothing']}, runs {r['runs']}")
