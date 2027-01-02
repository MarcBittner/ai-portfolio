"""Writes data/days/<name>.json: a yard, its plan and whether the plan is proven best.

    plan_days.py day                 the prepared day
    plan_days.py choices             the prepared day once more with each extra car
    plan_days.py practice 1 2 3      practice days by number
"""

import json
import sys

from make_yards import DATA, yard
from solve import solve_day

from haulplan.yard import with_car


def write(name, day, base=None, extra=None):
    plan, proven = solve_day(with_car(day, extra), base)
    out = {"plan": plan, "proven": proven}
    if name.startswith("practice"):
        out = {"yard": day, **out}
    (DATA / "days").mkdir(exist_ok=True)
    (DATA / "days" / f"{name}.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(name, "proven" if proven else "not proven", flush=True)


def main(what, numbers):
    prepared = json.loads((DATA / "yard.json").read_text())
    if what == "day":
        write("day", prepared)
    elif what == "choices":
        base = json.loads((DATA / "days" / "day.json").read_text())["plan"]
        for choice in json.loads((DATA / "choices.json").read_text()):
            write(choice["key"], prepared, base, choice["car"])
    else:
        for n in map(int, numbers):
            write(f"practice_{n:02}", yard(5000 + n))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
