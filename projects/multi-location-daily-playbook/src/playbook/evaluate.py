"""Offline eval, scored per part. Exit code is the gate."""
from __future__ import annotations

import sys

from playbook import brief, invoices
from playbook.forecast import backtest


def evaluate() -> dict:
    bt = backtest()
    raw = invoices.run(False)
    truth = set(invoices.truth_keys())
    real = {invoices.key(c) for c in raw if c["verdict"] == "real"}
    loose = {invoices.key(c) for c in raw}
    tp = len(real & truth)
    prec_loose = len(loose & truth) / len(loose)
    fx = brief.facts("campus")
    good = brief.template(fx)
    bad_cases = [good.replace("468", "512"), good + " Ballpark Grill is also busy.",
                 good.replace("$184", "$900")]
    caught = sum(brief.check(t, fx) is not None for t in bad_cases)
    out = {
        "forecast": {**bt, "pass": bt["model_mape"] < bt["naive_mape"]},
        "invoice_scan": {"raised": len(loose), "real_after_second_pass": len(real), "true_problems": len(truth),
                         "precision_loose": round(prec_loose, 2),
                         "precision_second_pass": round(tp / len(real), 2) if real else 0,
                         "recall": round(tp / len(truth), 2), "pass": real == truth},
        "brief_checker": {"clean_text_passes": brief.check(good, fx) is None, "bad_texts_caught": f"{caught}/{len(bad_cases)}",
                          "pass": brief.check(good, fx) is None and caught == len(bad_cases)},
    }
    out["pass"] = all(v["pass"] for v in out.values() if isinstance(v, dict))
    return out


if __name__ == "__main__":
    import json
    r = evaluate()
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["pass"] else 1)
