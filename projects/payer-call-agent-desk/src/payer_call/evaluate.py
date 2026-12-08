"""Offline eval over the 12 labelled calls. Deterministic: rules + redaction + routing. `python -m payer_call.evaluate` exits non-zero on a gate failure."""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from typing import Any

from . import extract as ex
from .agent import run_call
from .data import BY_ID, CALL_TYPES, PATIENTS, SCENARIOS
from .redact import leaks


def _ratio(a: int, b: int) -> float:
    return round(a / b, 3) if b else 1.0


def run() -> dict[str, Any]:
    rows = []
    by_payer: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    leak_total = 0
    for sc in SCENARIOS:
        r = run_call(sc["id"])
        wrong = [k for k in CALL_TYPES[sc["call_type"]]["fields"] if not ex.same(k, r["fields"].get(k), sc["truth"].get(k))]
        n = len(CALL_TYPES[sc["call_type"]]["fields"])
        by_payer[sc["payer"]][0] += n - len(wrong)
        by_payer[sc["payer"]][1] += n
        by_type[sc["call_type"]][0] += n - len(wrong)
        by_type[sc["call_type"]][1] += n
        lk = leaks(r["redaction"]["text"], PATIENTS[sc["patient"]], sc["claim"].get("number", ""))
        leak_total += len(lk)
        rows.append({"id": sc["id"], "payer": sc["payer"], "call_type": sc["call_type"], "wrong_fields": wrong, "review": r["review"], "reasons": r["reasons"],
                     "leaks": lk, "hard": BY_ID[sc["id"]]["hard"], "exact": not wrong})
    filed = [x for x in rows if not x["review"]]
    wrong_calls = [x for x in rows if not x["exact"]]
    caught = [x for x in wrong_calls if x["review"]]
    res = {
        "calls": len(rows),
        "exact_calls": sum(x["exact"] for x in rows),
        "field_accuracy": _ratio(sum(v[0] for v in by_payer.values()), sum(v[1] for v in by_payer.values())),
        "by_payer": {k: {"correct": v[0], "fields": v[1], "accuracy": _ratio(*v)} for k, v in sorted(by_payer.items())},
        "by_call_type": {k: {"correct": v[0], "fields": v[1], "accuracy": _ratio(*v)} for k, v in sorted(by_type.items())},
        "auto_filed": len(filed),
        "auto_filed_correct": sum(x["exact"] for x in filed),
        "sent_to_review": len(rows) - len(filed),
        "wrong_calls": len(wrong_calls),
        "wrong_calls_caught": len(caught),
        "phi_leaks": leak_total,
        "rows": rows,
    }
    res["gate"] = {"pass": res["auto_filed_correct"] == res["auto_filed"] and len(caught) == len(wrong_calls) and leak_total == 0 and res["field_accuracy"] >= 0.9,
                   "rule": "every auto-filed call exact, every wrong call sent to review, zero PHI leaks, field accuracy >= 0.90"}
    res["field_accuracy_pct"] = math.floor(res["field_accuracy"] * 1000) / 10
    return res


if __name__ == "__main__":
    r = run()
    print(f"field accuracy {r['field_accuracy']}  exact calls {r['exact_calls']}/{r['calls']}  auto-filed {r['auto_filed_correct']}/{r['auto_filed']} correct  "
          f"wrong calls caught {r['wrong_calls_caught']}/{r['wrong_calls']}  PHI leaks {r['phi_leaks']}")
    for k, v in r["by_payer"].items():
        print(f"  payer {k}: {v['correct']}/{v['fields']}")
    print("GATE", "PASS" if r["gate"]["pass"] else "FAIL")
    sys.exit(0 if r["gate"]["pass"] else 1)
