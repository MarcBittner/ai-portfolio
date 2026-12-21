"""Token-budgeted conversation memory: newest turns stay verbatim, older ones fold into a short extractive summary."""

import math


def tokens(text: str) -> int:
    return math.ceil(len(text.split()) * 1.3)


def fold(older: list[tuple[str, str]]) -> str:
    return " | ".join(" ".join(t.split()[:10]) for r, t in older if r == "manager")


def window(turns: list[tuple[str, str]], budget: int, reserve: int = 0) -> dict:
    keep: list[tuple[str, str]] = []
    used = reserve
    for role, text in reversed(turns):
        cost = tokens(text) + 1
        if used + cost > budget:
            break
        keep.insert(0, (role, text))
        used += cost
    dropped = turns[: len(turns) - len(keep)]
    memory = fold(dropped)
    mem_cost = tokens(memory) if memory else 0
    while keep and used + mem_cost > budget:
        role, text = keep.pop(0)
        used -= tokens(text) + 1
        dropped.append((role, text))
        memory = fold(dropped)
        mem_cost = tokens(memory)
    return {"kept": keep, "dropped": dropped, "memory": memory, "tokens": used + mem_cost, "budget": budget}
