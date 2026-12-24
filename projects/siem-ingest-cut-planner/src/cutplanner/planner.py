"""Find the set of cuts that reaches a volume target while losing the least detection.

A rule only feels the cuts on its own log source, so each source is solved on its own (every subset of
its cuts) and the sources are then combined, keeping only choices that nothing else beats on all of
volume saved, detection weight lost and number of changes. The result is exact, not a heuristic.
"""

import itertools

from . import replay


def _front(options):
    """Keep options no other beats: more saved, no more loss, no more cuts."""
    options.sort(key=lambda o: (-o[0], o[1], o[2]))
    kept = []
    for o in options:
        replay.check_time()
        if not any(k[1] <= o[1] and k[2] <= o[2] for k in kept):
            kept.append(o)
    return kept


def _source_options(ws, source, weight):
    cuts = [c for c in ws.cuts if c["source"] == source["id"] and not replay.forbidden(c, source)]
    rules = [r for r in ws.rules if r.source == source["id"]]
    before = replay.volume(source, [])[0]
    options = []
    for size in range(len(cuts) + 1):
        for combo in itertools.combinations(cuts, size):
            saved = before - replay.volume(source, list(combo))[0]
            if size and saved <= 1e-9:
                continue
            loss = sum(weight[r.title] for r in rules
                       if replay.is_loss(replay.judge(r, source, list(combo))))
            options.append((round(saved, 3), loss, size, tuple(c["id"] for c in combo)))
    return _front(options)


def _frontier(ws):
    _, weight = replay.working(ws)
    front = [(0.0, 0, 0, ())]
    for source in ws.sources:
        front = _front([(round(a[0] + b[0], 3), a[1] + b[1], a[2] + b[2], a[3] + b[3])
                        for a in front for b in _source_options(ws, source, weight)])
    return front


def plan(ws, target):
    front = _frontier(ws)
    before = sum(replay.volume(s, [])[0] for s in ws.sources)
    need = before - target - 0.05
    reaching = [o for o in front if o[0] >= need]
    if reaching:
        best = min(reaching, key=lambda o: (o[1], o[2], -o[0]))
    else:
        best = min(front, key=lambda o: (-o[0], o[1], o[2]))
    lossless = max(o[0] for o in front if o[1] == 0)
    result = replay.evaluate(ws, best[3])
    return {**result, "met": bool(reaching), "target": round(target, 1),
            "lowest_without_loss": round(before - lossless, 1)}
