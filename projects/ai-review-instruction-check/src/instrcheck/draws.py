"""One check of one wording: parts, a blind draw, the reading, the sums and the answer."""

import random

from . import reader, stats, wordings

# What was agreed for this matter before the first draw. No law sets these.
AGREED = {"date": "2026-12-18", "found": 80, "found_low": 70, "wrong": 40}
PARTS = ("marked", "rejected", "error")


def split(data, wording):
    parts = {name: [] for name in PARTS}
    for no in data.mails:
        a = data.answer(wording, no)
        name = "error" if a is None else "marked" if a["relevant"] else "rejected"
        parts[name].append(no)
    return parts


def draw(parts, seed):
    rng = random.Random(seed)
    sample = []
    for name in PARTS:
        sample += rng.sample(parts[name], stats.sample_size(name, len(parts[name])))
    rng.shuffle(sample)
    return sample


def _pc(x):
    return round(100 * x)


def _judge(figures, through):
    reasons = []
    found, low, wrong = _pc(figures.found), _pc(figures.found_low), _pc(figures.wrong)
    if found < AGREED["found"]:
        reasons.append((f"the AI missed about {100 - found} of every 100 mails that matter",
                        ("Read the missed mails, say in the instruction what they have in common, "
                        "then draw again.")))
    elif low < AGREED["found_low"]:
        reasons.append((f"it may have found as few as {low} of 100 mails that matter",
                        "Improve the instruction, or agree a larger sample before the next draw."))
    if through:
        reasons.append((f"{len(through)} mail(s) with legal advice would have gone to the city",
                        ("Keep these back, have a lawyer check the AI's legal advice marks and say "
                        "in the instruction who the lawyer is.")))
    if wrong > AGREED["wrong"]:
        reasons.append((f"{wrong} of 100 mails the AI marked do not matter",
                        "Narrow the instruction, or plan for people to read what it marked."))
    return reasons


def check(data, wording, seed):
    parts = split(data, wording)
    sample = draw(parts, seed)
    read = reader.read(sample)
    part_of = {no: name for name, numbers in parts.items() for no in numbers}
    counted = {name: stats.Part(len(parts[name]),
                                sum(part_of[no] == name for no in sample),
                                sum(part_of[no] == name and read[no].rel for no in sample))
               for name in PARTS}
    f = stats.figures(counted)
    # A mail with no usable answer is not marked free to go: a person has to read it.
    through = [no for no in sample if read[no].advice and part_of[no] != "error"
               and not data.advice_marked(wording, no)]
    missed = [no for no in sample if read[no].rel and part_of[no] != "marked"]
    wrong = [no for no in sample if not read[no].rel and part_of[no] == "marked"]
    # Code words first: misses under the code name are where the cause shows.
    missed.sort(key=lambda no: ("Heron" not in data.mails[no]["subject"] + data.mails[no]["body"]))
    reasons = _judge(f, through)
    unread = {name: (len(parts[name]), counted[name].read,
                     sum(part_of[no] == name for no in through)) for name in PARTS}
    advice_possible = sum(
        stats.bounds(size, n, k, 80)[1] - k for size, n, k in unread.values() if size)
    not_read = sum(size - n for size, n, _ in unread.values())
    left = (f"none among {counted['rejected'].read} read; up to {f.unread_left} of the "
            f"{f.unread} not read could still matter"
            if counted["rejected"].hits + counted["error"].hits == 0 else
            f"about {round(f.left)} mails that matter (range {f.left_low} to {f.left_high})")
    lines = [
        (f"Found: about {_pc(f.found)} of every 100 mails that matter "
        f"(range {_pc(f.found_low)} to {_pc(f.found_high)})."),
        (f"Marked wrongly: about {_pc(f.wrong)} of every 100 the AI marked do not matter "
        f"(range {_pc(f.wrong_low)} to {_pc(f.wrong_high)})."),
        f"Still among the mails the AI rejected: {left}.",
    ]
    advice_line = (
        f"Legal advice not marked by the AI: {len(through)} among the {len(sample)} read."
        if through else
        f"Legal advice not marked by the AI: none among the {len(sample)} read; up to "
        f"{advice_possible} of the {not_read} not read could be."
    )
    unanswered = counted["error"].read
    if unanswered:
        advice_line += (f" {unanswered} mail{'s' if unanswered > 1 else ''} had no usable answer "
                        "from the AI and must be read by a person.")
    answer = ("Stop: " + reasons[0][0] + "." if reasons
              else "Good enough to use, by what was agreed.")
    return {
        "wording": wording, "version": wordings.WORDINGS[wording]["version"], "seed": seed,
        "size": len(sample), "sample": sample,
        "sizes": {name: len(parts[name]) for name in PARTS},
        "counts": {name: [p.size, p.read, p.hits] for name, p in counted.items()},
        "stopped": bool(reasons), "answer": answer,
        "reasons": [{"why": why, "next": nxt} for why, nxt in reasons],
        "lines": lines, "advice_line": advice_line, "advice_through": through,
        "missed": missed, "wrong": wrong,
        "found": _pc(f.found), "wrong_pc": _pc(f.wrong),
        "part_of": {no: part_of[no] for no in sample},
    }
