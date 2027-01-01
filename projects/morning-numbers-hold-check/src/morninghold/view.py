"""Turns a desk into the words and values the page shows."""

import re

from . import checks, engine
from .data import AGREED, read_csv
from .steps import NUMBERS, STEPS
from .trace import reads

FILES = [("loans", "Loans, from the lending system"), ("payments", "Payments, from the lending system"),
         ("applications", "Applications, from the customer system"), ("deposits", "Deposits, the bank's list of money it received")]
COMPARED = [("fees", "received"), ("interest", "received"), ("bank", "received")]


def _join(words):
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def _plain(columns):
    return sorted({checks.PLAIN[c] for _, c in columns if c}) or ["which rows there are"]


def _step_reads(step):
    return {pair for pair in reads(engine.SCHEMA, step.sql) if pair[1]}


def _path(key, held_columns):
    """Sentences from the number back to the files; a held column comes first."""
    number = NUMBERS[key]
    direct = reads(engine.SCHEMA, number.sql)
    used = [name for name in STEPS if any(table == name for table, _ in direct)]
    own = [pair for pair in direct if pair[0] not in STEPS and pair[1]]
    sentences = []
    for table, column in held_columns:
        if not column:
            continue
        through = [n for n in used if (table, column) in _step_reads(STEPS[n])]
        words = checks.PLAIN[column]
        if (table, column) in own:
            sentences.append(f"{number.title} reads {words}.")
        elif through:
            sentences.append(f"{number.title} reads {STEPS[through[0]].words}, and that reads {words}.")
        if not re.search(rf"\b{column}\b", number.expr):
            sentences.append(f"This number never shows {words}: it only decides what is counted.")
        break
    if not sentences:
        parts = [STEPS[n].words for n in used] + (_plain(own) if own or not used else [])
        sentences.append(f"{number.title} reads {_join(parts)}.")
    for name in used:
        sentences.append(f"To know {STEPS[name].words}, it reads {_join(_plain(_step_reads(STEPS[name])))}.")
    return sentences


def _sql(key):
    direct = reads(engine.SCHEMA, NUMBERS[key].sql)
    steps = [f"-- {s.words}\n{s.sql}" for n, s in STEPS.items() if any(t == n for t, _ in direct)]
    return "\n\n".join([*steps, f"-- {NUMBERS[key].title.lower()}\n{NUMBERS[key].sql}"])


def _why(key, result, loaded=None):
    held = result.held.get(key)
    if held:
        reasons = dict.fromkeys(result.blamed[pair] for pair in held)
        return "Held because " + "; ".join(reasons) + "."
    read = _join(_plain(engine.depends(key)))
    if loaded and ("payments", "amount") in engine.depends(key):
        return (f"Good: the amount was rebuilt from amount_received by the repair you approved "
                f"({engine.READINGS[loaded][0]}). What it reads ({read}) then passed the checks on it.")
    return f"Good: what it reads ({read}) arrived as agreed and passed the checks on it."


def _mixed(published):
    nights = {k: row["night"] for k, row in published.items()}
    apart = [pair for pair in COMPARED if nights[pair[0]] != nights[pair[1]]]
    if not apart:
        return ""
    by_night = {}
    for key in dict.fromkeys(k for pair in apart for k in pair):
        by_night.setdefault(nights[key], []).append(NUMBERS[key].title.lower())
    said = "; ".join(f"{_join(titles)}: {night} night" for night, titles in by_night.items())
    return f"Not from the same night, so do not divide one by the other. {said[0].upper()}{said[1:]}."


def _files(tonight):
    found = []
    for name, words in FILES:
        header, _ = read_csv(tonight[name])
        gone = [c for c in AGREED[name] if c not in header]
        came = [c for c in header if c not in AGREED[name]]
        note = " ".join([f"The column {_join(gone)} is gone." if gone else "",
                         f"The column {_join(came)} is new." if came else ""]).strip()
        found.append({"words": words, "changed": bool(gone or came), "note": note})
    return found


def state(desk):
    loaded = desk.loaded()
    out = {"checked": desk.checked, "files": _files(desk.tonight), "teams": [], "sentence": "", "mixed_nights": "",
           "loaded": loaded, "readings": [{"key": k, "words": words} for k, (words, _) in engine.READINGS.items()],
           "usual_held": 0}
    if not desk.checked:
        return out
    published = desk.published()
    teams = {}
    for key, number in NUMBERS.items():
        row = published[key]
        held = row["night"] == "Monday"
        teams.setdefault(number.team, []).append({
            "key": key, "title": number.title, "value": engine.shown(key, row["value"]), "held": held,
            "night_words": f"held, from {row['night']} night" if held else f"from {row['night']} night",
            "path": _path(key, desk.result.held.get(key, [])), "sql": _sql(key), "why": _why(key, desk.result, loaded)})
    out.update(teams=[{"team": t, "numbers": n} for t, n in teams.items()], sentence=desk.sentence(),
               mixed_nights=_mixed(published), usual_held=len(engine.usual_way(desk.result.blamed)))
    return out
