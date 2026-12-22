"""Discrete event simulation: members arrive, wait, get matched, and free the slot when they leave."""
import heapq
import random

from .features import retrieve, vector
from .optimize import first_come, integer_program
from .world import eligible, make_member, true_stay_probability

DAYS = 56
PATIENCE = 10
EPISODE = 28

POLICIES = [("rules", "Rules score, first come first served"), ("greedy", "Live model, first come first served"),
            ("optimized", "Live model + daily integer program")]


def arrivals(seed, per_day):
    rng = random.Random(seed)
    out = []
    for day in range(DAYS):
        for _ in range(sum(rng.random() < per_day / 20 for _ in range(20))):
            m = make_member(rng, 100000 + len(out))
            m["arrived"] = day
            # Common random numbers: each member carries the same luck under every policy.
            m["luck"] = rng.random()
            out.append(m)
    return out


def run(db, therapists, rates, predict, rules_predict, slot_factor=1.0, seed=11, per_day=7):
    by_id = {t["id"]: t for t in therapists}
    people = arrivals(seed, per_day)
    pools = {m["id"]: retrieve(db, m) for m in people}
    pairs = [(m, t) for m in people for t in pools[m["id"]]]
    rows = [vector(m, by_id[t], rates.get(t, 0.5)) for m, t in pairs]
    scores = {"rules": rules_predict(rows), "model": predict(rows)}
    results = []
    for key, label in POLICIES:
        which = "rules" if key == "rules" else "model"
        options = {m["id"]: [] for m in people}
        for (m, t), s in zip(pairs, scores[which], strict=True):
            options[m["id"]].append((t, float(s)))
        slots = {t["id"]: round(t["open_slots"] * 2 * slot_factor) for t in therapists}
        frees, queue, waits, stayed, matched, lost = [], [], [], 0, 0, 0
        for day in range(DAYS):
            while frees and frees[0][0] <= day:
                slots[heapq.heappop(frees)[1]] += 1
            queue += [m for m in people if m["arrived"] == day]
            lost += sum(day - m["arrived"] > PATIENCE for m in queue)
            queue = [m for m in queue if day - m["arrived"] <= PATIENCE]
            batch = [dict(m, waiting_days=day - m["arrived"]) for m in queue]
            assign = integer_program if key == "optimized" else first_come
            chosen = assign(batch, options, slots)
            for m in batch:
                t = chosen.get(m["id"])
                if t is None:
                    continue
                assert eligible(m, by_id[t])
                good = m["luck"] < true_stay_probability(m, by_id[t])
                matched += 1
                stayed += good
                waits.append(m["waiting_days"])
                slots[t] -= 1
                heapq.heappush(frees, (day + EPISODE, t))
            queue = [m for m in queue if m["id"] not in chosen]
        results.append({"key": key, "label": label, "arrived": len(people), "matched": matched, "kept_coming": stayed,
                        "gave_up": lost, "still_waiting": len(queue), "average_wait_days": round(sum(waits) / max(len(waits), 1), 1)})
    return results
