"""The washer or the tool: four groups of checked cabinets and Fisher's exact test."""

from math import comb

from . import trace

STATED_LOAD = 40  # percent; this product's own choice, not taken from a standard
HOT_AT_FULL_LOAD = 30  # degrees C above the neighbouring joints, scaled to full load
ALPHA = 0.05
SMALLEST_GROUP = 5
KEYS = [(w, s) for w in ("first", "second") for s in ("3", "other")]


def fisher(a, b, c, d):
    """Two-sided p-value for the table [[a, b], [c, d]]."""
    row, col, n = a + b, a + c, a + b + c + d
    if not n:
        return 1.0

    def ways(x):
        return comb(col, x) * comb(n - col, row - x)

    seen = ways(a)
    total = sum(w for x in range(max(0, row + col - n), min(row, col) + 1) if (w := ways(x)) <= seen)
    return min(1.0, total / comb(n, row))


def is_hot(load, above):
    # Heat in a joint grows with the square of the current.
    return above / (load / 100) ** 2 > HOT_AT_FULL_LOAD


def usable(rec, serial):
    return [(day, load, above) for day, load, above in rec.readings.get(serial, []) if load >= STATED_LOAD]


def group_of(rec, hits, serial):
    """None for a cabinet whose washers are mixed or unknown: it cannot count for either washer."""
    if hits.get(serial) in ("may", "kit"):
        return None
    return ("second" if serial in hits else "first",
            "3" if rec.cabinets[serial]["Station"] == "3" else "other")


def four_groups(rec, reported):
    """((hot, checked) per group, readings set aside for too little load)."""
    hits = trace.washer(rec)
    counts = {k: [0, 0] for k in KEYS}
    set_aside = 0
    for serial, readings in rec.readings.items():
        if serial == reported:
            continue
        good = usable(rec, serial)
        set_aside += len(readings) - len(good)
        key = group_of(rec, hits, serial)
        if good and key:
            counts[key][0] += any(is_hot(load, above) for _, load, above in good)
            counts[key][1] += 1
    return {k: tuple(v) for k, v in counts.items()}, set_aside


def compare(groups, one, other):
    (hot1, n1), (hot2, n2) = groups[one], groups[other]
    p = fisher(hot1, n1 - hot1, hot2, n2 - hot2)
    higher = n1 and n2 and hot2 / n2 > hot1 / n1
    return {"p": p, "differs": bool(higher and p < ALPHA)}


def comparisons(groups):
    return {
        "washer_at_3": compare(groups, ("first", "3"), ("second", "3")),
        "washer_elsewhere": compare(groups, ("first", "other"), ("second", "other")),
        "station_with_first": compare(groups, ("first", "other"), ("first", "3")),
        "station_with_second": compare(groups, ("second", "other"), ("second", "3")),
    }


def decide(groups):
    if min(n for _, n in groups.values()) < SMALLEST_GROUP:
        return "untold"
    c = comparisons(groups)
    washer = c["washer_at_3"]["differs"] or c["washer_elsewhere"]["differs"]
    tool = c["station_with_first"]["differs"] or c["station_with_second"]["differs"]
    return "both" if washer and tool else "washer" if washer else "tool" if tool else "untold"


def next_checks(rec, groups, reported, how_many=5):
    """Unchecked cabinets that would fill the thinnest groups first."""
    hits = trace.washer(rec)
    picked = []
    for key in sorted(KEYS, key=lambda k: groups[k][1]):
        open_ = [s for s, cab in rec.cabinets.items()
                 if s != reported and cab["Status"] in ("customer", "ready")
                 and not usable(rec, s) and group_of(rec, hits, s) == key]
        open_.sort(key=lambda s: (rec.cabinets[s]["Status"] != "customer", s))
        picked += [(s, key) for s in open_[: how_many - len(picked)]]
        if len(picked) >= how_many:
            break
    return picked
