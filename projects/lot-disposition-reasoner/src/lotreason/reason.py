"""Solve the policy with clingo and turn the answer set into a proof per lot."""

import clingo

from .data import CHAMBERS, LOTS, SUBCLASSES
from .excursion import chambers
from .rules import CONDITIONS, RULES, program

BY_ID = {r.id: r for r in RULES}


def with_measurements(cd: dict[str, int]) -> list[dict]:
    known = {x["lot_id"] for x in LOTS}
    if set(cd) - known:
        raise ValueError("unknown lot")
    return [{**x, "cd": cd.get(x["lot_id"], x["cd"])} for x in LOTS]


def facts(lots: list[dict], excursions: list[str]) -> str:
    out = [f"subclass({c},{p})." for c, p in SUBCLASSES.items()]
    out += [f'excursion("{c}").' for c in excursions]
    for x in lots:
        i = f'"{x["lot_id"]}"'
        out.append(f'grade({i},{x["grade"]}). chamber({i},"{x["chamber"]}").')
        out.append(f"particles({i},{x['particles']}). queue_hours({i},{x['queue_hours']}).")
        if x["cd"] is not None:
            out.append(f"cd({i},{x['cd']}).")
    return "\n".join(out)


def solve(text: str) -> list[clingo.Symbol]:
    ctl = clingo.Control(["--models=2"])
    ctl.add("base", [], text)
    ctl.ground([("base", [])])
    models = []
    ctl.solve(on_model=lambda m: models.append(m.symbols(shown=True)))
    if len(models) != 1:
        raise ValueError(f"the rules give {len(models)} answers, expected one")
    return models[0]


def evidence(lot: dict, condition: str) -> str:
    value = {
        "cd_out": lambda: f"CD {lot['cd'] / 10:.1f} nm",
        "cd_ok": lambda: f"CD {lot['cd'] / 10:.1f} nm",
        "dirty": lambda: f"{lot['particles']} particles",
        "queued": lambda: f"{lot['queue_hours']} hours",
        "engineering": lambda: f"grade {lot['grade']}",
        "high_reliability": lambda: f"{lot['grade']} is a kind of high reliability",
        "excursion": lambda: f"{lot['chamber']} on tool {CHAMBERS[lot['chamber']]}",
    }[condition]()
    return f"{CONDITIONS[condition][0]} ({value})"


def disposition(effects: set[str], unknown: bool) -> str:
    blocking = effects - {"waive"}
    if len(blocking) > 1:
        return "conflict"
    if blocking:
        return blocking.pop()
    # Nothing blocks the lot, but a release needs the measurement.
    return "measure" if unknown else "release"


def evaluate(cd: dict[str, int], order: list[tuple[str, str]]) -> list[dict]:
    lots = with_measurements(cd)
    hot = [c["chamber"] for c in chambers() if c["excursion"]]
    atoms = solve(program(order) + "\n" + facts(lots, hot))
    stands, beaten, unknown = {}, {}, set()
    for a in atoms:
        args = a.arguments
        if a.name == "stands":
            stands.setdefault(args[1].string, []).append(args[0].name.upper())
        elif a.name == "defeated":
            key = (args[1].string, args[0].name.upper())
            beaten.setdefault(key, []).append(args[2].name.upper())
        elif a.name == "unknown":
            unknown.add(args[0].string)

    out = []
    for lot in lots:
        i = lot["lot_id"]
        won = sorted(stands.get(i, []))
        proof = [
            {
                "rule": r,
                "title": BY_ID[r].title,
                "effect": BY_ID[r].effect,
                "because": [evidence(lot, c) for c in BY_ID[r].when],
                "defeated_by": [],
            }
            for r in won
        ]
        proof += [
            {
                "rule": r,
                "title": BY_ID[r].title,
                "effect": BY_ID[r].effect,
                "because": [evidence(lot, c) for c in BY_ID[r].when],
                "defeated_by": sorted(by),
            }
            for (lot_id, r), by in sorted(beaten.items())
            if lot_id == i
        ]
        verdict = disposition({BY_ID[r].effect for r in won}, i in unknown)
        out.append({**lot, "verdict": verdict, "unknown": i in unknown, "proof": proof})
    return out
