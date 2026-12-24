"""Puts the readings, the verdict and the reasons together, for the sample and for a visitor's own log."""
import numpy as np

from . import board
from . import estimate as est
from .verdict import decide, pick


def readings(person, w, found, slot, found_now, slot_now) -> dict:
    """The three offline readings of one run, all from the same rows."""
    one = np.ones(len(person))
    return {"logged": est.ratio(person, found * one, one),
            "corrected": est.ratio(person, found * w, w),
            "lift": est.ratio(person, (slot.astype(float) - slot_now) * w, slot_now * w)}


def as_json(r: dict) -> dict:
    return {k: v.json() if v else None for k, v in r.items()}


def verdict_json(v) -> dict:
    return {"answer": v.answer, "days_needed": v.days_needed}


def slice_table(names: dict, w, sessions, found, slot, found_now, slot_now) -> list[dict]:
    out = []
    for name, m in names.items():
        total = float(w[m].sum())

        def share(x, m=m, total=total):
            return float((x[m] * w[m]).sum()) / total if total else None

        def saves(x, m=m):
            return float((x[m] * w[m]).sum()) / sessions * 100

        out.append({"name": name, "rows": int(m.sum()), "found_now": share(found_now), "found": share(found),
                    "saves_now": saves(slot_now), "saves": saves(slot)})
    return out


def sample(beside: bool, depth: int, days: int, smallest: float, harm: float, cap: float | None) -> dict:
    m = board.B["log_day"] < days
    person, chance = board.B["log_person"][m], board.B["log_chance"][m]
    w, sessions = est.weights(chance, cap), days * board.PEOPLE
    found_now, slot_now = (x[m] for x in board.flags("production", False, depth))
    even = chance < 2 * board.EVEN_CHANCE
    base = readings(person, w, found_now, slot_now, found_now, slot_now)
    now = float((slot_now * w).sum()) / sessions
    out, verdicts = [], {}
    for key, info in board.RUNS.items():
        found, slot = (x[m] for x in board.flags(key, beside, depth))
        r = readings(person, w, found, slot, found_now, slot_now)
        verdicts[key] = decide(r["lift"], days, smallest, harm)
        swapped = board.swapped(key, beside, depth)
        per_show = 100 / (sessions * swapped) if swapped else 0
        out.append({**info, **as_json(r), "verdict": verdict_json(verdicts[key]), "swapped": swapped,
                    "saves": float((slot * w).sum()) / sessions,
                    "taken_out": float(((slot_now & ~slot) * w).sum()) * per_show,
                    "put_in": float(((slot & ~slot_now) * w).sum()) * per_show,
                    "slices": slice_table({k: v[m] for k, v in board.slices().items()}, w, sessions,
                                          found, slot, found_now, slot_now)})
    return {"runs": out, "pick": pick(verdicts),
            "production": {"logged": base["logged"].json(), "corrected": base["corrected"].json(), "saves": now},
            "log": {"days": days, "rows": len(person), "sessions": sessions, "even_rows": int(even.sum()),
                    "even_weight": float(w[even].sum() / w.sum()), "effective": est.effective_rows(w),
                    "largest": float(w.max())}}


def own(rows: dict, days: float, smallest: float, harm: float, cap: float | None) -> dict:
    w = est.weights(rows["p_shown"], cap)
    args = (rows["found_new"], rows["slot_new"], rows["found_now"], rows["slot_now"])
    r = readings(rows["person"], w, *args)
    now = readings(rows["person"], w, rows["found_now"], rows["slot_now"], rows["found_now"], rows["slot_now"])
    table = []
    for name in sorted(set(rows["slice"]))[:12]:
        m = rows["slice"] == name
        part = readings(rows["person"][m], w[m], *(a[m] for a in args))
        table.append({"name": name, "rows": int(m.sum()), "lift": part["lift"].json() if part["lift"] else None})
    return {**as_json(r), "now": as_json(now), "verdict": verdict_json(decide(r["lift"], days, smallest, harm)),
            "slices": table, "log": {"rows": len(w), "people": len(set(rows["person"].tolist())),
                                     "effective": est.effective_rows(w), "largest": float(w.max()),
                                     "top_share": float(np.sort(w)[-max(1, len(w) // 100):].sum() / w.sum())}}
