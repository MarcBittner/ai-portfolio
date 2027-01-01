"""The counting rules of a drill. No processes here, so each rule can be tested on its own."""

import re
from collections import Counter

# Made-up targets for a made-up shop.
LIMITS = {"down_seconds": 60.0, "lost": 0, "doubled": 0}


def drop_position(text):
    """Position to stop a replay at: the start of the transaction that drops the payments table."""
    position = transaction = None
    for line in text.splitlines():
        if line.startswith("# at "):
            position = int(line[5:])
        elif line.startswith("#") and re.search(r"\tGTID \d", line):
            transaction = position
        elif re.match(r"DROP TABLE .*`?payments`?", line):
            return transaction
    return None


def count(accepted, stored):
    """accepted: keys the shop was told are paid. stored: keys in the serving database, repeats included."""
    rows = Counter(stored)
    return {"lost": len(set(accepted) - set(rows)), "doubled": sum(n - 1 for n in rows.values())}


def down_seconds(events, broke_at, now=None):
    """(seconds payments could not be taken, recovered). events: (time, accepted) in time order."""
    refused = False
    for at, ok in events:
        if at < broke_at:
            continue
        if not ok:
            refused = True
        elif refused:
            return round(at - broke_at, 1), True
    if not refused:
        return 0.0, True
    end = now if now is not None else events[-1][0]
    return round(end - broke_at, 1), False


def verdict(down, recovered, lost, doubled, failed_step, limits):
    broken = []
    if not recovered or down > limits["down_seconds"]:
        broken.append("down")
    if lost > limits["lost"]:
        broken.append("lost")
    if doubled > limits["doubled"]:
        broken.append("doubled")
    if not broken:
        return {"kept": True, "broken": []}
    return {"kept": False, "broken": broken, "step": failed_step}
