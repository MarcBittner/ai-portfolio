"""Turns the messages and the habits into labels, the same labels every time.

Written before any scoring code. A label is "M", "R", "C", "Q" or "X" (more than one wish),
stored with the number of the rule the labeler went by.
"""

import hashlib
import random
from pathlib import Path

from . import habits

SEED = 20270104
HERE = Path(__file__).parent
PRIORITY = "MRC"
WISH_RULE = {"M": 1, "R": 2, "C": 3, "Q": 5, "P": 6}


def read_messages(name):
    out, source = [], None
    for line in (HERE / name).read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("== "):
            source = line[3:]
            continue
        parts = line.split("|")
        wishes = [(w[0], w[1:]) for w in parts[0].split(",")]
        row = {"source": source, "wishes": wishes, "text": parts[-1]}
        if len(parts) == 3:
            row["owner"] = parts[1]
        out.append(row)
    prefix = "t" if "test" in name else "m"
    for number, row in enumerate(out, 1):
        row["id"] = f"{prefix}{number:03d}"
    return out


def _dice(*key):
    digest = hashlib.sha256("|".join(map(str, (SEED, *key))).encode()).digest()
    return random.Random(digest)


def read_one(message, labeler, wording):
    """The (label, rule) one labeler writes for one message under one wording of rule 4."""
    dice = _dice(message["id"], labeler, wording)
    live = [(w, mark) for w, mark in message["wishes"] if mark != "x"]
    if len(live) > 1:
        label, rule = _many(live, habits.RULE4[(labeler, wording)][1], dice), 4
    else:
        wish = live[0][0]
        rule = WISH_RULE[wish]
        label = "Q" if wish == "P" else wish
        if wish == "P" and (labeler, 6) == (2, 6):
            label, rule = "R", 2
    if dice.random() < habits.SLIP_RATE:
        label = dice.choice([x for x in "MRCQ" if x != label])
        rule = 4 if len(live) > 1 else WISH_RULE[label]
    return label, rule


def _many(live, habit, dice):
    take = habit["take"]
    named = [w for w, _ in live]
    if take == "first":
        return named[0]
    if take == "last":
        return named[-1]
    if take == "money":
        return "M" if "M" in named else named[0]
    open_wishes = [w for w, mark in live if mark != "!"]
    if take == "many":
        if len(open_wishes) == 1 and dice.random() < habit["drops_tried"]:
            return open_wishes[0]
        return "X"
    if len(open_wishes) == 1:
        if dice.random() < habit.get("counts_tried", 0):
            return next(w for w, mark in live if mark == "!")
        return open_wishes[0]
    if dice.random() < habit.get("open_first", 0):
        return open_wishes[0]
    if dice.random() < habit.get("open_last", 0):
        return open_wishes[-1]
    return min(open_wishes, key=PRIORITY.index)


def label_all(messages, labelers, wording):
    return {m["id"]: [read_one(m, who, wording) for who in labelers] for m in messages}
