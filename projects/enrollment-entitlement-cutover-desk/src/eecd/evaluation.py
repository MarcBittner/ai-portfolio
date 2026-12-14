"""Labelled single-record cases for the parity classifier, scored against a plain field-by-field diff."""
import json
import sys

from eecd import parity

BASELINE = {"status_accuracy": 0.95, "cause_accuracy": 0.95, "defect_recall": 1.0, "defect_precision": 0.9}

_O = {"id": "o", "student": "s", "sku": "od-510", "date": "2026-01-10", "status": "paid"}
_X = {"expires": "2026-05-10", "attempts": 0}
_LT = {"expires": "2026-05-10T00:00:00-08:00", "attempts": 0}
_NS = {**_X, "subject": "idp|s"}

# (name, orders, legacy, new, expected, gold_status, gold_cause)
CASES = [
    ("identical", [_O], _LT, _NS, _X, "match", None),
    ("evening time zone", [_O], {**_LT, "expires": "2026-05-10T23:30:00-08:00"}, _NS, _X, "benign", "C7"),
    ("extension dropped", [_O, {**_O, "sku": "ext-30"}], {**_LT, "expires": "2026-06-09T00:00:00-08:00"}, _NS,
     {"expires": "2026-06-09", "attempts": 0}, "migration", "C1"),
    ("record missing", [_O], _LT, None, _X, "migration", "C3"),
    ("attempt zero", [{**_O, "sku": "cert"}], {"expires": "2027-01-10T00:00:00-08:00", "attempts": 1},
     {"expires": "2027-01-10", "attempts": 0, "subject": "idp|s"}, {"expires": "2027-01-10", "attempts": 1}, "migration", "C2"),
    ("no sign-in link", [_O], _LT, {**_X, "subject": None}, _X, "migration", "C4"),
    ("refund not revoked", [{**_O, "status": "refunded"}], _LT, None, None, "legacy", "C5"),
    ("transfer not applied", [{**_O, "status": "transferred", "to": "t"}], None, _NS, _X, "legacy", "C6"),
    ("both wrong", [_O], {**_LT, "expires": "2026-04-01T00:00:00-08:00"}, {**_NS, "expires": "2026-04-01"}, _X, "both", "C8"),
    ("one day off is benign", [_O], {**_LT, "expires": "2026-05-11T00:00:00-08:00"}, _NS, _X, "benign", "C7"),
    ("two days off in new", [_O], _LT, {**_NS, "expires": "2026-05-12"}, _X, "migration", "C9"),
    ("two days off in legacy", [_O], {**_LT, "expires": "2026-05-12T00:00:00-08:00"}, _NS, _X, "legacy", "C9"),
]


def _naive(legacy, new) -> bool:
    if (legacy is None) != (new is None):
        return True
    if legacy is None:
        return False
    return legacy["expires"] != new["expires"] or legacy.get("attempts", 0) != new.get("attempts", 0) or new.get("subject", "x") is None


def evaluate() -> dict:
    rows, ok_s, ok_c, tp, fp, fn, ntp, nfp, nfn = [], 0, 0, 0, 0, 0, 0, 0, 0
    for name, orders, L, N, E, gs, gc in CASES:
        s, c = parity.classify("course:510", L, N, E, orders)
        ok_s += s == gs
        ok_c += c == gc
        gold_def, pred_def, naive_def = gs == "migration", s == "migration", _naive(L, N)
        tp += gold_def and pred_def
        fp += (not gold_def) and pred_def
        fn += gold_def and not pred_def
        ntp += gold_def and naive_def
        nfp += (not gold_def) and naive_def
        nfn += gold_def and not naive_def
        rows.append({"case": name, "gold": [gs, gc], "got": [s, c], "naive_flags_defect": naive_def, "ok": (s, c) == (gs, gc)})
    n = len(CASES)
    metrics = {"status_accuracy": ok_s / n, "cause_accuracy": ok_c / n,
               "defect_recall": tp / (tp + fn) if tp + fn else 1.0, "defect_precision": tp / (tp + fp) if tp + fp else 1.0}
    naive = {"precision": ntp / (ntp + nfp) if ntp + nfp else 1.0, "recall": ntp / (ntp + nfn) if ntp + nfn else 1.0}
    return {"n": n, "metrics": metrics, "baseline": BASELINE, "naive": naive, "cases": rows,
            "gate": {"pass": all(metrics[k] >= v for k, v in BASELINE.items())}}


if __name__ == "__main__":
    r = evaluate()
    print(json.dumps(r["metrics"] | {"gate": r["gate"]["pass"]}))
    sys.exit(0 if r["gate"]["pass"] else 1)
