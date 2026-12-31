"""Verdicts for one automation. Nothing here is stored: the caller sends what is held."""

from itertools import combinations

from .graph import PERMISSIONS, access, lookup


def smallest_set(sample: dict) -> list[str]:
    """The fewest-changing, then fewest, then lowest-level permissions that cover every known call.

    Only permissions the list marks least privileged for one of the calls may be picked.
    """
    needs = []
    candidates = set()
    for call, _ in sample["calls"]:
        permitted = lookup(call)
        if not permitted:
            continue
        needs.append(set(permitted))
        candidates |= {n for n, least in permitted.items() if least} or set(permitted)

    def cost(names):
        return (
            sum(access(n) == "changes" for n in names),
            len(names),
            sum(PERMISSIONS[n]["level"] or 0 for n in names),
            names,
        )

    covering = [
        names
        for size in range(1, len(needs) + 1)
        for names in combinations(sorted(candidates), size)
        if all(need & set(names) for need in needs)
    ]
    return list(min(covering, key=cost))


def describe(name: str) -> dict:
    return {"name": name, "access": access(name), "title": PERMISSIONS[name]["title"]}


def check_call(call: str, why: str, held: list[str]) -> dict:
    permitted = lookup(call)
    allowed_by = [n for n in held if n in permitted]
    if not permitted:
        status = "unknown"
    else:
        status = "pass" if allowed_by else "refused"
    return {
        "call": call,
        "why": why,
        "access": "reads" if call.startswith("GET ") else "changes",
        "status": status,
        "allowed_by": allowed_by,
        "would_do": sorted(permitted, key=lambda n: (not permitted[n], access(n) == "changes", n)),
    }


def judge(name: str, sample: dict, small: list[str]) -> dict:
    """needed, too wide (swap it for a narrower one) or not needed (just take it out)."""
    used = [call for call, _ in sample["calls"] if name in lookup(call)]
    swaps = sorted({n for call in used for n in small if n in lookup(call)})
    if name in small:
        verdict = "needed"
        whys = [why[0].lower() + why[1:] for call, why in sample["calls"] if name in lookup(call)]
        reason = f"Needed to {'; '.join(whys)}."
    elif not used:
        verdict = "not needed"
        reason = "It allows none of the calls this code makes."
    elif set(swaps) <= set(sample["asks"]):
        verdict = "not needed"
        reason = f"{' and '.join(swaps)}, also asked for, already covers its calls."
    else:
        verdict = "too wide"
        reason = f"Use {' and '.join(swaps)} instead."
    return {**describe(name), "verdict": verdict, "reason": reason, "used_by": used}


def evaluate(sample: dict, held: list[str] | None = None) -> dict:
    """Check every call against the permissions held; by default, the ones the automation asks for."""
    held = sample["asks"] if held is None else list(dict.fromkeys(held))
    unheard = [n for n in held if n not in PERMISSIONS]
    if unheard:
        raise KeyError(unheard[0])
    small = smallest_set(sample)
    calls = [check_call(call, why, held) for call, why in sample["calls"]]
    return {
        "asked": [judge(n, sample, small) for n in sample["asks"]],
        "smallest": [describe(n) for n in small],
        "held": [{**describe(n), "needed": n in small} for n in held],
        "calls": calls,
        "counts": {s: sum(c["status"] == s for c in calls) for s in ("pass", "refused", "unknown")},
        "permissions_known": [describe(n) for n in PERMISSIONS],
    }
