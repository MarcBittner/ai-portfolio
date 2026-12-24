"""Compares the engine with real Terraform on random modules and random moved blocks.

Usage: python tools/fuzz_moves.py /path/to/terraform [seed] [cases]     (400 cases take about 25 seconds)

A case passes when both give the same plan, or both refuse. Terraform may list its errors in another order.
"""

import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent / "src")]

import record_moves as rec

from modulegate.plan import Module, Root, plan, read_state

ACTIONS = {"replace": ["delete", "create"]}


def resource(rng, name):
    kind = rng.choice(["one", "one", "count", "each"])
    keys = json.dumps(sorted(rng.sample(["x", "y", "z"], rng.randint(1, 2))))
    repeat = {"one": "", "count": f"  count = {rng.randint(0, 2)}\n", "each": f"  for_each = toset({keys})\n"}[kind]
    value = '"v"' if rng.random() < 0.6 else {"one": '"v"', "count": "count.index", "each": "each.key"}[kind]
    attr = rng.choice(["input", "triggers_replace"])
    return f'resource "terraform_data" "{name}" {{\n{repeat}  {attr} = {value}\n}}\n'


def case(rng):
    def module():
        return "".join(resource(rng, n) for n in rng.sample("abc", rng.randint(1, 3)))

    def address():
        return rng.choice("abcd") + rng.choice(["", "", "", "[0]", "[1]", '["x"]', '["y"]'])

    current, candidate, call = module(), module(), rec.CALL
    for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
        a, b = address(), address()
        if rng.random() < 0.8:
            candidate += rec.mv(rec.T + a, rec.T + b)
        else:
            call += rec.mv(rec.R + a, rec.R + b)
    return current, candidate, rec.CALL, call


def agrees(terraform, c):
    _, real = rec.record(terraform, "fuzz", c)
    ours = plan(Module({"m.tf": c[1]}), Module({"m.tf": c[0]}), Root(c[3]), read_state(json.dumps(real["state"]), "m"))
    changes = {}
    for x in ours.changes:
        entry = {"actions": ACTIONS.get(x.action, [x.action])}
        if x.was:
            entry["was"] = f"module.m.{x.was}"
        changes[f"module.m.{x.address}"] = entry
    want = real["expected"]
    return not ours.unknown and bool(ours.errors) == bool(want["errors"]) and changes == want["changes"]


if __name__ == "__main__":
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    cases = [case(rng) for _ in range(int(sys.argv[3]) if len(sys.argv) > 3 else 400)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda c: agrees(sys.argv[1], c), cases))
    for c, good in zip(cases, results, strict=True):
        if not good:
            print("--- differs\n" + c[0] + "=>\n" + c[1] + c[3])
    print(f"{sum(results)} of {len(results)} agree")
    sys.exit(not all(results))
