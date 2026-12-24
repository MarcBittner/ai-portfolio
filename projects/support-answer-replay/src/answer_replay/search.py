"""Uniform-cost search for a route to an answer's goal.

It works on its own compact copy of the map and shares no movement code with replay.py: a route found here
counts for nothing until the replay code has walked it.
"""
import heapq
from collections import Counter

from .models import Answer, AppMap, Route, same_words

LIMIT = 20_000


def find_route(a: Answer, m: AppMap, facts: dict[str, str], limit: int = LIMIT, anything_goes: bool = False) -> Route:
    """Cheapest route by (steps that are new to the old answer, steps).

    `anything_goes` drops the rule on side effects and counts steps only. It exists to show a person which
    shorter route was refused, never to propose one.
    """
    names = list(m.state)
    at = {n: i for i, n in enumerate(names)}
    known = {same_words(c) for c in a.controls()}
    allowed = {at[n] for n in a.may_change if n in at}
    if a.goal.kind == "state":
        if a.goal.name not in at:
            return Route(found=False, states_visited=0)
        allowed.add(at[a.goal.name])
        goal_at = at[a.goal.name]
    moves = {}
    for sid, screen in m.screens.items():
        moves[sid] = []
        for c in screen.controls:
            if any(facts.get(k) != v for k, v in c.when.items() if k in m.facts):
                continue
            needs = tuple((at[k], v) for k, v in c.when.items() if k in at)
            writes = tuple((at[k], v) for k, v in c.sets.items())
            flip = (at[c.toggles], *m.state[c.toggles].values) if c.toggles else None
            moves[sid].append((c.label, same_words(c.label), c.kind != "text", needs, writes, flip, c.leads_to or sid))

    first = (m.start, tuple(m.state[n].start for n in names))
    begin = first[1]
    best = {first: (0, 0)}
    came: dict = {}
    queue = [((0, 0), 0, first)]
    tie = 0
    closed = set()
    while queue:
        cost, _, here = heapq.heappop(queue)
        if here in closed:
            continue
        sid, values = here
        if (sid == a.goal.name) if a.goal.kind == "screen" else (values[goal_at] == a.goal.value):
            labels = []
            while here in came:
                here, label = came[here]
                labels.append(label)
            return Route(found=True, controls=labels[::-1], states_visited=len(closed) + 1)
        if len(closed) >= limit:
            return Route(found=None, states_visited=len(closed))
        closed.add(here)
        open_moves = [x for x in moves[sid] if all(values[i] == v for i, v in x[3])]
        same = Counter(x[1] for x in open_moves if x[2])
        for label, word, tappable, _, writes, flip, to in open_moves:
            # Two controls with one name on one screen cannot be told apart in a written step.
            if not tappable or same[word] != 1:
                continue
            after = list(values)
            for i, v in writes:
                after[i] = v
            if flip:
                i, low, high = flip
                after[i] = high if after[i] == low else low
            if not anything_goes and any(v != begin[i] and i not in allowed for i, v in enumerate(after)):
                continue
            there = (to, tuple(after))
            new = 0 if anything_goes or word in known else 1
            price = (cost[0] + new, cost[1] + 1)
            if there not in best or price < best[there]:
                best[there] = price
                came[there] = (here, label)
                tie += 1
                heapq.heappush(queue, (price, tie, there))
    return Route(found=False, states_visited=len(closed))
