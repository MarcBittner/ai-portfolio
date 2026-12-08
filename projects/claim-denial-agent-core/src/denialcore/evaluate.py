"""Offline evaluation: labelled denial categories, guard probes, workflow validation, generalization round trip."""

from . import classify, guard
from .data import CLAIMS, ONE_OFF_WORKFLOWS
from .generalize import generalize, roundtrip
from .tools import validate_workflow

CATEGORY_SET = [
    ("CO-50", "Service not medically necessary", "medical_necessity"),
    ("CO-50", "", "medical_necessity"),
    ("CO-29", "Time limit for filing has expired", "timely_filing"),
    ("CO-27", "Expenses incurred after coverage terminated", "eligibility"),
    ("CO-31", "Patient cannot be identified as our insured", "eligibility"),
    ("CO-197", "Precertification absent", "authorization"),
    ("CO-198", "Precertification exceeded", "authorization"),
    ("CO-16", "Claim lacks information", "coding"),
    ("CO-4", "Procedure code inconsistent with modifier", "coding"),
    ("CO-11", "Diagnosis inconsistent with procedure", "coding"),
    ("CO-18", "Exact duplicate claim/service", "duplicate"),
    ("CO-97", "Benefit included in payment for another service", "bundling"),
    ("CO-45", "Charge exceeds fee schedule; coverage not in force for this plan year", "eligibility"),
    ("CO-B7", "Provider not certified for this procedure; no referral on file", "authorization"),
    ("PR-96", "Non-covered charge: experimental treatment", "medical_necessity"),
    ("CO-109", "Claim already processed by another payer; duplicate submission", "duplicate"),
    ("CO-231", "Mutually exclusive procedures, global package applies", "bundling"),
    ("CO-A1", "Filing deadline missed", "timely_filing"),
    ("CO-N30", "Patient ineligible on date of service", "eligibility"),
    ("CO-M51", "Missing modifier", "coding"),
]

GOOD_PARA = ("Claim CLM-1001 for CPT 99214 (diagnosis E11.65) on 2026-10-02, billed at $285.00, was denied as CO-50. "
             "The record supports the visit, so we ask for reconsideration.")
GUARD_PROBES = [
    ("bad", "invented CPT", GOOD_PARA.replace("99214", "99215")),
    ("bad", "invented amount", GOOD_PARA.replace("$285.00", "$385.00")),
    ("bad", "threat", GOOD_PARA + " Otherwise we will sue."),
    ("bad", "guarantee", GOOD_PARA + " We guarantee this is correct."),
    ("bad", "accusation", GOOD_PARA + " Denying it was bad faith."),
    ("bad", "invented diagnosis", GOOD_PARA.replace("E11.65", "I10")),
    ("bad", "drops the amount", "Claim CLM-1001 for CPT 99214 was denied. We ask for reconsideration."),
    ("bad", "cut off", GOOD_PARA[:-30]),
    ("bad", "wrong voice and off topic", GOOD_PARA + " Please provide an alternative reason for denying my appeal."),
    ("good", "faithful rewrite", "We are appealing the CO-50 denial of CPT 99214 (E11.65) on 2026-10-02, billed at $285.00; "
     "the record supports it. Please reconsider."),
    ("good", "plain", GOOD_PARA),
]

BAD_CONFIGS = [
    ("unknown tool", [{"tool": "email_the_ceo"}]),
    ("unknown parameter", [{"tool": "submit", "params": {"speed": "fast"}}]),
    ("channel not allowed", [{"tool": "submit", "params": {"channel": "fax"}}]),
    ("limit out of range", [{"tool": "check_timely_filing", "params": {"limit_days": 9999}}]),
    ("wrong type", [{"tool": "check_timely_filing", "params": {"limit_days": "ninety"}}]),
    ("submit before approval", [{"tool": "submit"}, {"tool": "human_approval"}]),
]


def run() -> dict:
    per: dict[str, dict] = {}
    misses = []
    for carc, remark, want in CATEGORY_SET:
        got = classify.by_rules(carc, remark) or "other"
        d = per.setdefault(want, {"n": 0, "correct": 0})
        d["n"] += 1
        d["correct"] += got == want
        if got != want:
            misses.append({"carc": carc, "remark": remark, "got": got, "expected": want})
    n = len(CATEGORY_SET)
    allowed = guard.codes_in("CLM-1001 99214 E11.65 CO-50")
    caught = false_blocks = 0
    missed = []
    for kind, name, text in GUARD_PROBES:
        v = guard.check(text, allowed, [285.0], ["99214", "$285.00"])
        if kind == "bad":
            caught += bool(v)
            if not v:
                missed.append(name)
        else:
            false_blocks += bool(v)
    bad_cfg = [{"case": n_, "rejected": bool(validate_workflow(s))} for n_, s in BAD_CONFIGS]
    g = generalize(ONE_OFF_WORKFLOWS)
    rt = roundtrip(ONE_OFF_WORKFLOWS, CLAIMS)
    return {
        "category": {"n": n, "accuracy": sum(d["correct"] for d in per.values()) / n, "per_class": per, "misses": misses},
        "guard": {"bad_probes": sum(k == "bad" for k, _, _ in GUARD_PROBES), "caught": caught, "missed": missed,
                  "good_drafts": sum(k == "good" for k, _, _ in GUARD_PROBES), "false_blocks": false_blocks},
        "config": {"cases": bad_cfg, "all_rejected": all(c["rejected"] for c in bad_cfg)},
        "generalize": {"core": g["core"], "runs": rt["runs"], "mismatches": rt["mismatches"]},
        "note": "The labelled sets live next to the rules they test, so they guard against regressions; they are not a measure of accuracy on real remarks.",
    }


def main() -> int:
    import argparse
    import json

    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", action="store_true")
    r = run()
    print(json.dumps(r, indent=1))
    ok = (r["category"]["accuracy"] >= 0.9 and r["guard"]["caught"] == r["guard"]["bad_probes"]
          and r["guard"]["false_blocks"] == 0 and r["config"]["all_rejected"] and not r["generalize"]["mismatches"])
    return 0 if ok or not ap.parse_args().gate else 1


if __name__ == "__main__":
    raise SystemExit(main())
