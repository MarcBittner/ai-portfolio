"""Which rule splits the labelers, and is it the sentence or one person's reading of it."""

from collections import Counter

MIN_SPLITS = 10
MIN_SHARE = 0.25
TIMES_THE_REST = 2
ONE_PERSON = 0.8  # one labeler stands alone this often: "nearly always"


def _split(unit):
    return len({label for _, label, _ in unit}) > 1


def _alone(unit):
    """The labeler who stands alone against two who agree, else None."""
    counts = Counter(label for _, label, _ in unit)
    if sorted(counts.values()) != [1, 2]:
        return None
    return next(who for who, label, _ in unit if counts[label] == 1)


def analyse(units):
    """units: one list per message of (labeler, label, rule)."""
    belongs = {}
    for i, unit in enumerate(units):
        for rule in {r for _, _, r in unit}:
            belongs.setdefault(rule, set()).add(i)
    splits = {i for i, unit in enumerate(units) if _split(unit)}

    table = {}
    for rule, members in sorted(belongs.items()):
        alone = Counter(who for i in members & splits if (who := _alone(units[i])) is not None)
        table[rule] = {"rule": rule, "used": len(members), "split": len(members & splits),
                       "alone": dict(sorted(alone.items()))}

    # The rule whose messages split most often is looked at first, and its splits are then
    # set aside, so a second rule is not blamed for messages the first one already explains.
    open_messages = set(range(len(units)))
    persons, faulty = [], []
    while True:
        candidates = []
        for rule, members in belongs.items():
            mine = members & open_messages
            rest = open_messages - members
            share = len(mine & splits) / len(mine) if mine else 0
            rest_share = len(rest & splits) / len(rest) if rest else 0
            if (len(mine & splits) >= MIN_SPLITS and share >= MIN_SHARE
                    and share >= TIMES_THE_REST * rest_share):
                candidates.append((share, len(mine & splits), -rule, rule, mine & splits))
        if not candidates:
            break
        *_, rule, mine = max(candidates)
        alone = Counter(who for i in mine if (who := _alone(units[i])) is not None)
        who, times = alone.most_common(1)[0] if alone else (None, 0)
        if alone and times / sum(alone.values()) >= ONE_PERSON:
            persons.append({"rule": rule, "labeler": who})
        else:
            faulty.append((len(mine), rule))
        open_messages -= mine

    return {"rules": list(table.values()), "split_total": len(splits),
            "weak": max(faulty)[1] if faulty else None, "persons": persons}
