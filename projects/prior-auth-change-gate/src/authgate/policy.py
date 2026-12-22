"""Replays a review policy over invented past changes. What each check can catch is an assumption, shown on screen."""

import functools
import random

AREAS = ("decision", "codes", "member data", "other")
MINUTES = {"golden": 5, "scan": 2, "review": 45}


@functools.cache
def history(n=120, seed=11):
    rng = random.Random(seed)
    past = []
    for i in range(n):
        area = rng.choices(AREAS, weights=(22, 12, 10, 56))[0]
        lines = rng.choice((8, 15, 30, 60, 90, 180, 260, 420))
        tested = rng.random() > 0.3
        risk = {"decision": 0.3, "codes": 0.25, "member data": 0.2, "other": 0.08}[area]
        defect = rng.random() < risk + (0.1 if lines > 150 else 0) + (0 if tested else 0.08)
        past.append(
            {
                "n": i + 1,
                "area": area,
                "lines": lines,
                "tested": tested,
                "defect": defect,
                "visible": defect and rng.random() < (0.7 if lines <= 150 else 0.35),
            }
        )
    return tuple(past)


def replay(golden=True, scan=True, over_lines=150, untested=True):
    minutes = caught = escaped = reviewed = 0
    for c in history():
        found = False
        if golden and c["area"] in ("decision", "codes"):
            minutes += MINUTES["golden"]
            found |= c["defect"]
        if scan and c["area"] == "member data":
            minutes += MINUTES["scan"]
            found |= c["defect"]
        if c["lines"] > over_lines or (untested and not c["tested"]):
            minutes += MINUTES["review"]
            reviewed += 1
            found |= c["visible"]
        if c["defect"]:
            caught += found
            escaped += not found
    return {"hours": round(minutes / 60, 1), "reviewed": reviewed, "caught": caught, "escaped": escaped}


def compare(golden=True, scan=True, over_lines=150, untested=True):
    rows = [
        ("Your policy", replay(golden, scan, over_lines, untested)),
        ("A person reviews every change, no automated checks", replay(False, False, 0, True)),
        ("Automated checks only, no human review", replay(True, True, 10**9, False)),
        ("No gate at all", replay(False, False, 10**9, False)),
    ]
    mine = rows[0][1]
    everyone = rows[1][1]
    off = [name for name, on in (("golden cases", golden), ("identifier scan", scan)) if not on]
    note = [
        f"Decision: run golden cases on decision and code changes: {'yes' if golden else 'no'}.",
        f"Scan logs for member identifiers on member data changes: {'yes' if scan else 'no'}.",
        f"A person reviews changes over {over_lines} lines"
        + (" and any change without tests." if untested else ". Untested small changes are not reviewed."),
        (
            f"Cost over {len(history())} past changes: {mine['hours']} review hours. "
            f"Defects caught {mine['caught']}, escaped {mine['escaped']}."
        ),
        f"Alternative, review everything: {everyone['hours']} hours, escaped {everyone['escaped']}.",
        f"Known gap: {'turned off: ' + ', '.join(off) if off else 'other defects in small tested changes get through'}.",
        "Not known yet: how often a reviewer really spots a defect. The replay assumes it; measure it next quarter.",
    ]
    return {"rows": [{"name": n, **r} for n, r in rows], "note": "\n".join(note), "changes": len(history())}
