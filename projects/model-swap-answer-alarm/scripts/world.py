"""The made-up store: who asks what, and which answers each model gets wrong.

Nothing here is read by the alarm. It only makes the saved days.
"""

import hashlib
import random

KINDS = ["order", "returns", "setup", "warranty", "billing"]
MIX = [0.35, 0.22, 0.22, 0.09, 0.12]
USUAL = {"order": 0.03, "returns": 0.04, "setup": 0.04, "warranty": 0.06, "billing": 0.03}
PER_HOUR = 300
HOURS = 24
CHANGE_HOUR = 8  # 2 PM, counted from 6 AM
SCORER_NOISE = 0.01
CHECK_ANSWERS = 40


def rng(*parts) -> random.Random:
    return random.Random(hashlib.sha256("/".join(map(str, parts)).encode()).digest())


def day(seed, drop=None, mix_after=None, stricter_scorer_from=None, timeouts=0.004):
    """One day of requests. drop = (kind, extra wrong share, hour) for the new model."""
    r = rng("day", seed)
    rows = []
    for i in range(HOURS * PER_HOUR):
        hour = i // PER_HOUR
        mix = mix_after if mix_after and hour >= CHANGE_HOUR else MIX
        kind = r.choices(KINDS, mix)[0]
        hard = r.random()  # one difficulty per question, so both models miss the same hard ones
        new_share = USUAL[kind] + (drop[1] if drop and drop[0] == kind and hour >= drop[2] else 0)
        row = {
            "i": i,
            "t": i * 3600 // PER_HOUR,
            "kind": kind,
            "wrong_old": hard < USUAL[kind],
            "wrong_new": hard < new_share,
            "flip": r.random() < SCORER_NOISE,
            "strict": r.random() < 0.25,
            "timeout": r.random() < timeouts,
        }
        row["live"] = "new" if hour >= CHANGE_HOUR else "old"
        stricter = stricter_scorer_from is not None and hour >= stricter_scorer_from
        for model in ("old", "new"):
            wrong = row[f"wrong_{model}"] ^ row["flip"]
            row[f"scored_wrong_{model}"] = wrong or (stricter and row["strict"])
        rows.append(row)
    return rows


def checks(seed, stricter_scorer_from=None):
    """Each hour the scorer marks the same 40 answers again. Returns [(t, how many verdicts moved)]."""
    r = rng("checks", seed)
    out = []
    for hour in range(HOURS):
        stricter = stricter_scorer_from is not None and hour >= stricter_scorer_from
        moved = [r.random() < SCORER_NOISE / 2 or (stricter and i % 2 == 0 and r.random() < 0.5) for i in range(CHECK_ANSWERS)]
        out.append((hour * 3600, moved))
    return out


def shown_day():
    # The seed is the first one and was not chosen for its result.
    return day(1, drop=("warranty", 0.24, CHANGE_HOUR))


SPECIAL = {
    "mailing": {"mix_after": [0.25, 0.17, 0.17, 0.30, 0.11]},
    "scorer": {"stricter_scorer_from": 11},
    "timeouts": {"drop": ("warranty", 0.24, CHANGE_HOUR), "timeouts": 0.25},
}


def special_day(name):
    return day(f"special-{name}", **SPECIAL[name])
