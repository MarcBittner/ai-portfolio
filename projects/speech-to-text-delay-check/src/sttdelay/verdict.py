"""Which way of serving stays under a limit, counted from the recorded single times."""

import math
import statistics

WAYS = ["full-one", "full-batch", "small-one", "small-batch"]
NAMES = {
    "full-one": "Full size, one by one",
    "full-batch": "Full size, in batches",
    "small-one": "8-bit copy, one by one",
    "small-batch": "8-bit copy, in batches",
}
PHRASES = {
    "full-one": "the full-size model, one sentence at a time",
    "full-batch": "the full-size model, sentences together",
    "small-one": "the 8-bit copy, one sentence at a time",
    "small-batch": "the 8-bit copy, sentences together",
}


def slowest_in_a_hundred(samples):
    """The 99th percentile by nearest rank: 99 in a hundred are no slower than this one."""
    ordered = sorted(samples)
    return ordered[math.ceil(len(ordered) * 99 / 100) - 1]


def seconds(ms):
    return f"{ms / 1000:.2f} s"


def _change(new, old, less, more):
    percent = abs(new - old) / old * 100
    return f"{percent:.0f}% {less if new <= old else more}"


def _findings(data, rows, speakers):
    by = {r["way"]: r for r in rows}
    small, full = by["small-one"], by["full-one"]
    wait = _change(small["slowest_ms"], full["slowest_ms"], "less", "more")
    out = [f"The 8-bit copy, one sentence at a time: the slowest in a hundred waits {wait} than with the full-size model."]
    if speakers == 1:
        out.append("With one person a batch holds one sentence: one by one and in batches are the same work, and "
                   "the small gap between them is timing noise.")
    if speakers > 1:
        for copy, label in (("full", "the full-size model"), ("small", "the 8-bit copy")):
            one, batch = by[f"{copy}-one"], by[f"{copy}-batch"]
            out.append(f"Batching {label}: the slowest in a hundred waits "
                       f"{_change(batch['slowest_ms'], one['slowest_ms'], 'less', 'more')}, the typical wait is "
                       f"{_change(batch['typical_ms'], one['typical_ms'], 'shorter', 'longer')}.")
    change = small["wrong_per_hundred"] - full["wrong_per_hundred"]
    word = "more" if change > 0 else "fewer"
    out.append(f"The 8-bit copy gets {abs(change):.1f} {word} words in a hundred wrong than the full-size model."
               if round(change, 1) else "The 8-bit copy gets as many words wrong as the full-size model.")
    batched = [round(100 * e / data["ref_words"], 1) for e in data["errors"]["small-batch"].values()]
    if min(batched) != max(batched):
        out.append("In batches, what the 8-bit copy writes depends on which sentences share the batch: "
                   f"between {min(batched)} and {max(batched)} wrong words in a hundred across batch sizes.")
    return out


def judge(data, speakers, limit_ms):
    rows = []
    for way in WAYS:
        samples = [t for round_ in data["times_ms"][way][str(speakers)] for t in round_]
        slowest = slowest_in_a_hundred(samples)
        errors = data["errors"][way][str(speakers)]
        rows.append({
            "way": way,
            "name": NAMES[way],
            "slowest_ms": slowest,
            "typical_ms": statistics.median(samples),
            "samples": len(samples),
            "slower_samples": sum(1 for t in samples if t > slowest),
            "errors": errors,
            "wrong_per_hundred": round(100 * errors / data["ref_words"], 1),
            "size_mb": data["sizes_mb"][way.split("-")[0]],
            "under": slowest <= limit_ms,
        })

    def preference(row):
        # With one speaker a batch holds one sentence: the same work, so timing noise must not pick it.
        tie = row["way"].endswith("batch") if speakers == 1 else 0
        return row["errors"], tie, row["slowest_ms"]

    under = [r for r in rows if r["under"]]
    quickest = min(rows, key=lambda r: r["slowest_ms"])
    limit = seconds(limit_ms)
    if under:
        best = min(under, key=preference)
        take = best["way"]
        headline = (f"Take {PHRASES[take]}. The slowest in a hundred waits {seconds(best['slowest_ms'])}, "
                    f"within your {limit}. It gets {best['wrong_per_hundred']} words in a hundred wrong.")
    else:
        take = None
        headline = (f"None of the four is quick enough for {limit}. The quickest, {PHRASES[quickest['way']]}, "
                    f"keeps the slowest in a hundred waiting {seconds(quickest['slowest_ms'])}.")
    rounds = data["times_ms"]["full-one"][str(speakers)]
    return {"speakers": speakers, "rounds": len(rounds), "sentences": len(rounds[0]), "limit_ms": limit_ms, "rows": rows, "take": take,
            "quickest": quickest["way"], "headline": headline, "findings": _findings(data, rows, speakers)}
