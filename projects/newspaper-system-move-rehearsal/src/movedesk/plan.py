"""The proposed order. A table written by two systems ties them together; a call puts the called one first."""

from .estate import SYSTEMS, TABLE_WORDS


def group_of(system: str) -> tuple[str, ...]:
    group = {system}
    while True:
        tables = {t for s in group for t in SYSTEMS[s].writes}
        more = {key for key, s in SYSTEMS.items() if tables & set(s.writes)}
        if more <= group:
            return tuple(key for key in SYSTEMS if key in group)
        group |= more


def check_moved(moved: set[str]) -> None:
    unknown = moved - set(SYSTEMS)
    if unknown:
        raise ValueError("Unknown system.")
    for system in moved:
        if not set(group_of(system)) <= moved:
            raise ValueError("Two systems that share a table cannot end up on different sides.")


def names(keys) -> str:
    words = [SYSTEMS[k].name for k in keys]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _reason(group: tuple[str, ...]) -> str:
    calls = [k for k in SYSTEMS if k not in group and any(k in SYSTEMS[s].calls for s in group)]
    callers = [k for k, s in SYSTEMS.items() if k not in group and set(s.calls) & set(group)]
    parts = []
    if len(group) > 1:
        shared = set.intersection(*(set(SYSTEMS[s].writes) for s in group))
        parts.append(f"Both write the {TABLE_WORDS[min(shared)]}, so they move together.")
    parts.append(f"Comes after {names(calls)}, which it calls." if calls else "Calls no other system.")
    if callers:
        parts.append(f"{len(callers)} other systems call it." if len(callers) > 1 else "1 other system calls it.")
    worst = max(group, key=lambda s: SYSTEMS[s].risk)
    level = ("Low", "Medium", "High")[SYSTEMS[worst].risk - 1]
    parts.append(f"{level} risk: if it fails, {SYSTEMS[worst].if_it_fails}.")
    return " ".join(parts)


def order(moved: set[str]) -> list[dict]:
    """Among the groups whose calls are already on the new side: lowest risk first, then the most called."""
    done, steps = set(moved), []
    while len(done) < len(SYSTEMS):
        groups = {group_of(s) for s in SYSTEMS if s not in done}
        ready = [g for g in groups if all(c in done or c in g for s in g for c in SYSTEMS[s].calls)]

        def rank(group):
            callers = sum(bool(set(s.calls) & set(group)) for s in SYSTEMS.values())
            return max(SYSTEMS[s].risk for s in group), -callers, list(SYSTEMS).index(group[0])

        group = min(ready, key=rank)
        steps.append({"systems": list(group), "name": names(group), "reason": _reason(group)})
        done |= set(group)
    return steps
