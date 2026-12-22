"""Yard rules. A yard is {(bay, row): [container numbers, bottom to top]}; due is {number: pickup time}."""
MAX_TIER = 4


def find(yard, number):
    for key, stack in yard.items():
        if number in stack:
            return key, stack.index(number)
    return None


def slot(key, tier):
    return f"B{key[0]:02d}-{key[1]}-{tier}"


def distance(a, b):
    return abs(a[0] - b[0]) * 2 + abs(a[1] - b[1])


def plan_job(yard, due, number):
    """Overnight moves that dig out one container without burying another pickup.

    Returns None when nothing that leaves later sits on it, and {"moves": None} when no safe slot exists.
    """
    source, depth = find(yard, number)
    above = yard[source][depth + 1:]
    wrong = [i for i, n in enumerate(above) if n not in due or due[n] > due[number]]
    if not wrong:
        return None
    work = {k: list(s) for k, s in yard.items()}
    moves = []
    for mover in reversed(above[wrong[0]:]):
        leaves = due.get(mover)
        safe = [k for k, s in work.items() if k != source and len(s) < MAX_TIER
                and all(n not in due or (leaves is not None and leaves <= due[n]) for n in s)]
        if not safe:
            return {"moves": None}
        dest = min(safe, key=lambda k: (distance(source, k), len(work[k]), k))
        work[source].pop()
        moves.append({"container": mover, "from": slot(source, len(work[source]) + 1),
                      "to": slot(dest, len(work[dest]) + 1), "from_stack": source, "to_stack": dest})
        work[dest].append(mover)
    return {"moves": moves}


def apply(yard, moves):
    for move in moves:
        yard[move["to_stack"]].append(yard[move["from_stack"]].pop())


def morning_rehandles(yard, due):
    """Run tomorrow's pickups in time order; each box lifted off a target goes to the nearest stack with room."""
    work = {k: list(s) for k, s in yard.items()}
    count = 0
    for number in sorted(due, key=lambda n: (due[n], n)):
        source, depth = find(work, number)
        while len(work[source]) > depth + 1:
            dest = min((k for k, s in work.items() if k != source and len(s) < MAX_TIER),
                       key=lambda k: (distance(source, k), k))
            work[dest].append(work[source].pop())
            count += 1
        work[source].pop()
    return count
