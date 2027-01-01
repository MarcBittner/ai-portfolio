"""Writes the 60 prepared releases and, in a separate file, their right answers.

The groups are always in the order own, shared, forgetful, old_computer, terminal.
`new`/`old` are shop counts per group, `p_new`/`p_old` the share of shops that truly get in.
"""

import json
import random
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "bench"
KINDS = {  # kind: (work, laid aside)
    "one_group_broken": (12, 6),
    "all_fine": (9, 5),
    "fault_hits_both": (6, 2),
    "mix_only_looks_bad": (5, 3),
    "group_too_small": (4, 2),
    "small_fall": (4, 2),
}


def release(kind, n, rng):
    new = [rng.randint(150, 260), *(rng.randint(60, 110) for _ in range(4))]
    base = [rng.uniform(0.90, 0.96) for _ in range(5)]
    old_p, new_p = base[:], [min(0.99, p + rng.uniform(0.0, 0.03)) for p in base]
    right, fault, mix = "go", None, None
    if kind == "one_group_broken":
        g = 1 + n % 4
        new_p[g] = old_p[g] - rng.uniform(0.16, 0.35)
        right = "stop"
    elif kind == "fault_hits_both":
        fault = {"day": 2, "share": round(rng.uniform(0.35, 0.6), 2)}
    elif kind == "mix_only_looks_bad":
        hard = 1 + n % 4
        old_p[hard] = new_p[hard] = rng.uniform(0.62, 0.72)
        mix = hard
    elif kind == "group_too_small":
        g = 1 + n % 4
        new[g] = rng.randint(6, 14)
        if n % 2:
            new_p[g] = old_p[g] - rng.uniform(0.2, 0.35)
            right = "stop"
    elif kind == "small_fall":
        new_p = [p - rng.uniform(0.03, 0.05) for p in old_p]
        right = "small_fall"
    old = [c * 4 for c in new]
    if mix is not None:  # far more shops of the hard group end up in the trial
        old[mix] = max(40, new[mix])
        new[mix] = new[mix] * 3
    spec = {"new": new, "old": old, "p_new": [round(p, 3) for p in new_p],
            "p_old": [round(p, 3) for p in old_p]}
    if fault:
        spec["fault"] = fault
    return spec, right


def main():
    rng = random.Random(20261209)
    releases, right, number = {}, {}, 0
    for kind, (work, aside) in KINDS.items():
        for n in range(work + aside):
            number += 1
            rid = f"r{number:02d}"
            releases[rid], answer = release(kind, n, rng)
            right[rid] = {"set": "work" if n < work else "aside", "kind": kind, "right": answer}
    BENCH.mkdir(exist_ok=True)
    for name, data in (("releases.json", releases), ("right.json", right)):
        lines = ",\n".join(f'"{k}": {json.dumps(v)}' for k, v in data.items())
        (BENCH / name).write_text("{\n" + lines + "\n}\n")


if __name__ == "__main__":
    main()
