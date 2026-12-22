"""Assign a queue of members to therapists with limited open slots."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix

WAIT_WEIGHT = 0.02
SEEN_VALUE = 1.0


def value(score, waiting_days):
    # Seeing someone at all is worth more than any score gap; longer waits break ties.
    return SEEN_VALUE + score + WAIT_WEIGHT * waiting_days


def first_come(queue, options, slots):
    """Each member, in arrival order, takes the best therapist still open."""
    left, out = dict(slots), {}
    for m in sorted(queue, key=lambda m: -m["waiting_days"]):
        open_ = [(s, t) for t, s in options[m["id"]] if left.get(t, 0) > 0]
        if open_:
            _, t = max(open_)
            left[t] -= 1
            out[m["id"]] = t
    return out


def integer_program(queue, options, slots):
    """Maximise total value: each member at most once, each therapist at most their open slots."""
    pairs = [(m, t, s) for m in queue for t, s in options[m["id"]] if slots.get(t, 0) > 0]
    if not pairs:
        return {}
    members = {m["id"]: i for i, m in enumerate(queue)}
    therapists = {t: len(members) + i for i, t in enumerate(sorted({t for _, t, _ in pairs}))}
    rows = [members[m["id"]] for m, _, _ in pairs] + [therapists[t] for _, t, _ in pairs]
    cols = list(range(len(pairs))) * 2
    A = csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(members) + len(therapists), len(pairs)))
    upper = [1] * len(members) + [slots[t] for t in therapists]
    c = -np.array([value(s, m["waiting_days"]) for m, _, s in pairs])
    res = milp(c, constraints=LinearConstraint(A, -np.inf, upper), integrality=np.ones(len(pairs)), bounds=Bounds(0, 1), options={"time_limit": 5})
    if res.x is None:
        return first_come(queue, options, slots)
    return {m["id"]: t for (m, t, _), x in zip(pairs, res.x, strict=True) if x > 0.5}
