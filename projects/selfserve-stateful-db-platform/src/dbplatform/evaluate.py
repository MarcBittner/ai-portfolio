"""Rule-reader accuracy per field on the hand-written cases. `python -m dbplatform.evaluate` exits 1 below the floor."""

from __future__ import annotations

import sys

from .samples import EVAL_CASES, EVAL_FLOOR
from .spec import read_request


def evaluate() -> dict:
    per: dict[str, list[int]] = {}
    wrong: list[dict] = []
    for text, want in EVAL_CASES:
        got = read_request(text)
        for field, value in want.items():
            hit = got.get(field) == value
            row = per.setdefault(field, [0, 0])
            row[0] += hit
            row[1] += 1
            if not hit:
                wrong.append({"request": text, "field": field, "want": value, "got": got.get(field)})
        wrong += [{"request": text, "field": f, "want": None, "got": got[f]} for f in got.keys() - want.keys()]
    hits, total = sum(r[0] for r in per.values()), sum(r[1] for r in per.values())
    return {"fields": {k: {"correct": v[0], "total": v[1]} for k, v in sorted(per.items())}, "correct": hits, "total": total,
            "floor": EVAL_FLOOR, "passed": hits / total >= EVAL_FLOOR, "misses": wrong}


def main() -> int:
    r = evaluate()
    for name, f in r["fields"].items():
        print(f"{name:16} {f['correct']}/{f['total']}")
    print(f"{'all':16} {r['correct']}/{r['total']} (floor {r['floor']:.0%}) {'PASS' if r['passed'] else 'FAIL'}")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
