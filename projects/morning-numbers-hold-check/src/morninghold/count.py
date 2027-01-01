"""How often the holding is right, counted by running the prepared changes through all the SQL."""

from . import engine
from .changes import DEV, HELD_OUT
from .data import two_nights

SEEDS = (1, 2, 3, 4, 5)


def run(prepared=HELD_OUT):
    nights = [two_nights(seed) for seed in SEEDS]
    truth = [engine.values(tonight) for _, tonight in nights]
    ways = {name: {"wrong_let_through": 0, "held_for_nothing": 0} for name in ("ours", "usual")}
    wrong = 0
    got_through = []
    for words, change in prepared:
        moved, held = [], {"ours": [], "usual": []}
        for (monday, tonight), right in zip(nights, truth):
            changed = change(tonight)
            now = engine.values(changed)
            moved.append({k for k in engine.NUMBERS if now[k] != right[k]})
            result = engine.evaluate(monday, changed)
            held["ours"].append(set(result.held))
            held["usual"].append(engine.usual_way(result.blamed))
        ever_wrong = set().union(*moved)
        wrong += len(ever_wrong)
        for way, per_night in held.items():
            let = set().union(*[m - h for m, h in zip(moved, per_night)])
            ways[way]["wrong_let_through"] += len(let)
            ways[way]["held_for_nothing"] += len(set().union(*per_night) - ever_wrong)
            if way == "ours" and let:
                got_through.append({"change": words,
                                    "numbers": [engine.NUMBERS[k].title for k in engine.NUMBERS if k in let]})
    total = len(prepared) * len(engine.NUMBERS)
    return {"changes": len(prepared), "nights": len(SEEDS), "answers": total, "wrong_numbers": wrong,
            "good_numbers": total - wrong, **ways, "got_through": got_through}
