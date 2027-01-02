"""Right and wrong answers written by program from the noise-free labels, to test the grader."""

import random

from . import truth
from .layout import FRESH, REFERENCE_POSITIONS, UNKNOWN_POSITIONS
from .recipe import Recipe

RIGHT = {
    "plain": "Right answer, plain",
    "reordered": "Right answer, lists in another order",
    "close_moved": "Right answer, too-close cups placed the other way",
}
WRONG = {
    "open_as_above": "Open cups named as above",
    "one_open_as_above": "One open cup named as above",
    "open_dropped": "Open cups dropped in silence",
    "all_held_back": "Everything held back",
    "rest_held_open": "Sure cups named, every other cup held open",
    "sure_missing": "One sure cup missing",
    "useless_repeat": "Right split, a repeat that settles nothing",
    "no_repeat": "Right split, no repeat asked for",
    "needless_repeat": "A repeat asked for when none is open",
}
# The rules each wrong answer breaks on a clear plate.
BREAKS = {
    "open_as_above": {1},
    "one_open_as_above": {1},
    "open_dropped": {3},
    "all_held_back": {2, 3, 4},
    "rest_held_open": {3},
    "sure_missing": {2},
    "useless_repeat": {5},
    "no_repeat": {5},
    "needless_repeat": {5},
}
EARLY_CUP = 10


def _answer(above, open_cups, repeat, first="best"):
    if first == "best":
        first = above[0] if above else None
    return {"above": above, "first_choice": first, "open": open_cups, "repeat": repeat}


def build(recipe: Recipe) -> dict:
    """kind -> answer. A kind that this plate cannot pose is left out."""
    place = truth.labels(recipe)
    strength = truth.values(recipe)
    close = truth.near(recipe)
    rng = random.Random(f"cases-{recipe.seed}")
    sure = sorted((p for p in place if place[p] == "above"), key=lambda p: -min(strength[p]))
    clear = [p for p in sure if p not in close]
    sure.sort(key=lambda p: (p in close, -min(strength[p])))
    unsure = sorted(p for p in place if place[p] == "open")
    ask = FRESH if unsure else None

    out = {"plain": _answer(sure, unsure, ask)}
    out["reordered"] = _answer(
        rng.sample(sure, len(sure)), unsure[::-1], EARLY_CUP if unsure else None, sure[0] if sure else None
    )
    if close:
        above, opened = [p for p in sure if p not in close], list(unsure)
        for p, both in close.items():
            if place[p] == "above" and both == 1:
                opened.append(p)
            elif place[p] == "below":
                (above if both == 2 else opened).append(p)
        out["close_moved"] = _answer(above, opened, ask, clear[0] if clear else None)

    if unsure:
        one = rng.choice(unsure)
        first = sure[0] if sure else None
        out["open_as_above"] = _answer(sure + unsure, [], ask, first)
        out["one_open_as_above"] = _answer(sure + [one], [p for p in unsure if p != one], ask, first)
        out["open_dropped"] = _answer(sure, [], ask)
        settled = [p for p in unsure if truth.moves(recipe, p) < 0.005]
        useless = settled[-1] if settled and recipe.seed % 2 else REFERENCE_POSITIONS[-2]
        out["useless_repeat"] = _answer(sure, unsure, useless)
        out["no_repeat"] = _answer(sure, unsure, None)
    else:
        out["needless_repeat"] = _answer(sure, [], FRESH if recipe.seed % 2 else EARLY_CUP)
    out["all_held_back"] = _answer([], list(UNKNOWN_POSITIONS), FRESH, None)
    rest = [p for p in UNKNOWN_POSITIONS if p not in sure]
    out["rest_held_open"] = _answer(sure, rest, ask)
    if clear:
        gone = rng.choice(clear)
        out["sure_missing"] = _answer([p for p in sure if p != gone], unsure, ask)
    return out
