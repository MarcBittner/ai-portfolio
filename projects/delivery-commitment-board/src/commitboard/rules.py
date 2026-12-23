from math import ceil

NOW = 3
QUARTER = 13
NOTICE = 2
DOCS_MAX_AGE = 90


def forecast(commitments: list[dict], engineers: dict[str, int], needs: dict[int, list[int]]) -> dict[int, dict]:
    """Each team works its list one item at a time, in priority order. An item also waits for what it needs."""
    queues = {t: sorted((c for c in commitments if c["team"] == t), key=lambda c: c["priority"]) for t in engineers}
    by_id = {c["id"]: c for c in commitments}
    free = dict.fromkeys(engineers, NOW)
    done: dict[int, dict] = {}
    while any(queues.values()):
        moved = False
        for team, queue in queues.items():
            if not queue or any(n not in done for n in needs.get(queue[0]["id"], [])):
                continue
            c = queue.pop(0)
            blocker = max(needs.get(c["id"], []), key=lambda n: done[n]["week"], default=None)
            start, cause = free[team], ""
            if blocker is not None and done[blocker]["week"] > start:
                start = done[blocker]["week"]
                b = by_id[blocker]
                cause = f"Waits on {b['title']} ({b['team']}), forecast week {start}"
            week = start + ceil(c["effort"] / engineers[team])
            free[team] = week
            status = "Will miss" if week > c["due_week"] else "At risk" if week == c["due_week"] else "On track"
            if not cause:
                cause = f"{c['effort']} engineer-weeks across {engineers[team]} engineers, from week {start}"
            done[c["id"]] = {"week": week, "status": status, "cause": cause}
            moved = True
        if not moved:
            raise ValueError("dependencies form a loop")
    return done
