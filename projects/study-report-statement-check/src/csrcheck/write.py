"""Writes plain result sentences straight from the cells. Used when no model answers, and as the known-good text in the self-test."""

from .tables import STATS, Cell, Tables


def _join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def _where(c: Cell) -> str:
    name = c.population[0].lower() + c.population[1:]
    if not name.endswith(("set", "population")):
        name += " patients" if not name.endswith("patients") else ""
    return f"In the {name}" if not name.startswith("all ") else f"Of {name}"


def _p(c: Cell) -> str:
    return f"p{c.shown}" if c.below else f"p={c.shown}"


def _name(arm: str) -> str:
    first, _, rest = arm.partition(" ")
    return f"{first.lower() if first.istitle() else first} {rest}".strip()


def sentences_for(t: Tables, measure: str, only: set[str] | None = None, part: str = "") -> list[str]:
    """Sentences for one result. `only` keeps them to some groups, `part` to the levels or to the comparisons with control."""
    out = []
    name = _cased(measure, t.words[measure][0])
    control = _name(t.control) if t.control else "control"
    for visit in dict.fromkeys(c.visit for c in t.of(measure)):
        cells = {(c.arm, c.stat): c for c in t.of(measure) if c.visit == visit}
        at = f" at {visit}" if visit else ""
        counts, means, diffs, tests = [], [], [], []
        for a in t.arms:
            if only and a not in only:
                continue
            got = {s: cells.get((a, s)) for s in STATS}
            if got["n"] or got["pct"]:
                pct = f"{got['pct'].shown}%" if got["pct"] else ""
                if got["n"]:
                    said = f"{got['n'].shown} of {got['N'].shown} patients" if got["N"] else f"{got['n'].shown} patients"
                    said += f" ({pct})" if pct else ""
                else:
                    said = f"{pct} of patients"
                counts.append(f"{said} with {_name(a)}")
            if got["mean"]:
                spread = next((f" ({s.upper()} {got[s].shown})" for s in ("se", "sd") if got[s]), "")
                means.append(f"{got['mean'].shown}{spread} with {_name(a)}")
            if got["diff"]:
                bits = [f"95% CI {got['ci_low'].shown} to {got['ci_high'].shown}"] if got["ci_low"] and got["ci_high"] else []
                bits += [_p(got["p"])] if got["p"] else []
                diffs.append(f"{got['diff'].shown}{f' ({chr(59).join(bits)})' if bits else ''} for {_name(a)}".replace(";", "; "))
            elif got["p"]:
                tests.append(f"{_p(got['p'])} for {_name(a)}")
        where = _where(next(iter(cells.values())))
        if part != "compared":
            if counts:
                out.append(f"{where}, {name}{at} was recorded for {_join(counts)}.")
            if means:
                out.append(f"{where}, the mean {name}{at} was {_join(means)}.")
        if part != "levels":
            if diffs:
                out.append(f"For {name}{at}, the difference from {control} was {_join(diffs)}.")
            if tests:
                out.append(f"For {name}{at}, the comparison with {control} gave {_join(tests)}.")
    return [s.replace(" -", " −") for s in out]


def _cased(measure: str, word: str) -> str:
    """Keeps the capitals the table uses, as in HbA1c."""
    for w in measure.replace("(", " ").split():
        if w.lower() in word and w != w.lower() and not w.istitle():
            word = word.replace(w.lower(), w)
    return word


def section(t: Tables) -> str:
    return " ".join(s for m in t.measures for s in sentences_for(t, m))
