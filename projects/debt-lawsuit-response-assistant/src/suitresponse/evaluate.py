"""Offline evaluation on the labelled set: reproducible to the digit, no model involved.

python -m suitresponse.evaluate [--gate]
"""

import json
import sys
from datetime import date, timedelta

from .analysis import DEFENCES, analyse
from .cases import labelled
from .extract import extract
from .verify import BAD_MODEL_OUTPUT, check_narration

FIELDS = (("state", "state"), ("amount", "amount"), ("served_date", "served_date"), ("service_method", "service_method"),
          ("plaintiff_type", "plaintiff_type"))  # fmt: skip
GATE = {"state": 1.0, "served_date": 0.95, "service_method": 0.95, "plaintiff_type": 0.9, "amount": 0.85, "deadline": 0.85,
        "defence_recall": 0.85, "defence_precision": 0.9, "escalation_recall": 0.95, "wrong_flagged": 0.9, "drift_caught": 1.0}  # fmt: skip


def _ratio(a: int, b: int) -> float:
    return round(a / b, 4) if b else 1.0


def run() -> dict:
    cases = labelled()
    ok = {k: 0 for k, _ in FIELDS}
    ok["deadline"] = 0
    wrong = flagged_wrong = 0
    tp = fp = fn = 0
    e_tp = e_fp = e_fn = e_tn = 0
    per_defence = {d: [0, 0, 0] for d in DEFENCES}
    for c in cases:
        fields = extract(c["text"])
        a = analyse(fields, date.fromisoformat(c["as_of"]))
        t = c["truth"]
        for k, name in FIELDS:
            good = fields[name].value == t[k]
            ok[k] += good
            if not good:
                wrong += 1
                flagged_wrong += fields[name].confidence < 0.8
        ok["deadline"] += (a["deadline"] or {}).get("date") == t["deadline"]
        got = {d["id"] for d in a["defences"] if d["status"] == "applies"}
        want = set(t["defences"])
        for d in DEFENCES:
            per_defence[d][0] += d in got and d in want
            per_defence[d][1] += d in got and d not in want
            per_defence[d][2] += d not in got and d in want
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        pred, gold = a["needs_reviewer"], t["escalate"]
        e_tp += pred and gold
        e_fp += pred and not gold
        e_fn += gold and not pred
        e_tn += not pred and not gold
    n = len(cases)
    drift = _drift_check(cases)
    result = {
        "cases": n,
        "field_accuracy": {k: _ratio(v, n) for k, v in ok.items()},
        "wrong_values_flagged_low_confidence": _ratio(flagged_wrong, wrong),
        "wrong_values": wrong,
        "defence": {
            "precision": _ratio(tp, tp + fp),
            "recall": _ratio(tp, tp + fn),
            "per_id": {d: {"tp": v[0], "fp": v[1], "fn": v[2]} for d, v in per_defence.items()},
        },  # fmt: skip
        "escalation": {
            "precision": _ratio(e_tp, e_tp + e_fp),
            "recall": _ratio(e_tp, e_tp + e_fn),
            "tp": e_tp,
            "fp": e_fp,
            "fn": e_fn,
            "tn": e_tn,
        },  # fmt: skip
        "number_drift": drift,
    }
    return result


def _drift_check(cases: list[dict]) -> dict:
    """Wrong narrations must be caught; the code's own narration must never be flagged."""
    caught = clean_flagged = bad_total = 0
    ids_dropped = 0
    for c in cases:
        a = analyse(extract(c["text"]), date.fromisoformat(c["as_of"]))
        if not a["deadline"] or not a["fields"]["amount"]["value"]:
            continue
        amount = float(a["fields"]["amount"]["value"])
        dl = a["deadline"]["date"]
        for bad in (
            f"The claim is ${amount + 100:,.2f}.",
            f"Your answer is due {date.fromisoformat(dl) + timedelta(days=9):%B} {(date.fromisoformat(dl) + timedelta(days=9)).day}, "
            f"{(date.fromisoformat(dl) + timedelta(days=9)).year}.",
            f"You have {a['deadline']['days'] + 40} days.",
            BAD_MODEL_OUTPUT,
        ):
            bad_total += 1
            r = check_narration(bad, a)
            caught += r["overridden"]
        good = check_narration(a["template_narration"], a)
        clean_flagged += good["overridden"]
        ids_dropped += bool(check_narration("See [D-ESTOPPEL-9].", a)["dropped_ids"])
    n = bad_total // 4
    return {"bad_outputs": bad_total, "caught": caught, "rate": _ratio(caught, bad_total),
            "false_alarms_on_code_text": clean_flagged, "hallucinated_id_dropped": f"{ids_dropped}/{n}"}  # fmt: skip


def gate_failures(r: dict) -> list[str]:
    got = {**r["field_accuracy"], "defence_recall": r["defence"]["recall"], "defence_precision": r["defence"]["precision"],
           "escalation_recall": r["escalation"]["recall"], "wrong_flagged": r["wrong_values_flagged_low_confidence"],
           "drift_caught": r["number_drift"]["rate"]}  # fmt: skip
    return [f"{k}: {got[k]} < {v}" for k, v in GATE.items() if got[k] < v]


def main() -> int:
    r = run()
    print(json.dumps(r, indent=1))
    fails = gate_failures(r)
    for f in fails:
        print("GATE FAIL", f, file=sys.stderr)
    return 1 if fails and "--gate" in sys.argv else 0


if __name__ == "__main__":
    raise SystemExit(main())
