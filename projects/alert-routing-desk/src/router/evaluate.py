"""Score the router on seeded made-up outages. The label is the service the fault was injected into, not anything the router computes."""

import random

from router.engine import group, incident
from router.world import RUNBOOKS, SERVICES, TEAMS

GENERIC = ["error rate high", "p99 latency high", "health check failing", "requests timing out"]
SPECIFIC = {svc: words.split() for svc, _, words, _ in RUNBOOKS.values()}


def cases(n: int = 200, seed: int = 7) -> list[tuple[str, list[dict]]]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        root = rng.choice(sorted(SERVICES))
        hit, frontier = [], [root]
        while frontier:
            current = frontier.pop(0)
            callers = [s for s, (_, deps) in SERVICES.items() if current in deps and s not in hit and s != root]
            for c in callers:
                if rng.random() < 0.6:
                    hit.append(c)
                    frontier.append(c)
        order = hit + ([root] if rng.random() < 0.85 or not hit else [])
        rng.shuffle(order)
        alerts = []
        for i, s in enumerate(order, 1):
            words = SPECIFIC.get(s)
            msg = " ".join(rng.sample(words, 3)) if s == root and words and rng.random() < 0.7 else rng.choice(GENERIC)
            alerts.append({"id": f"A{i}", "service": s, "message": msg})
        out.append((root, alerts))
    return out


def evaluate(threshold: float) -> dict:
    total = baseline = right = routed = routed_right = 0
    for root, alerts in cases():
        groups = group(alerts)
        biggest = max(groups, key=len)
        inc = incident(biggest, threshold)
        truth = TEAMS[SERVICES[root][0]]
        total += 1
        baseline += inc["first_alert_team"] == truth
        right += inc["team"] == truth
        if inc["decision"] == "route":
            routed += 1
            routed_right += inc["team"] == truth
    return {"incidents": total, "first_alert_right": baseline, "desk_first_guess_right": right,
            "routed_alone": routed, "routed_alone_right": routed_right, "sent_to_a_person": total - routed}
