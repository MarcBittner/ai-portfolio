"""Labelled claim-checker eval with a regression gate. `python -m appwriter.evaluate [--write-baseline]`."""
import json
import sys
from pathlib import Path

from appwriter.checker import ALL_CHECKS, check_sentence

POSTING = "Own reliability, credits and API costs as the product grows and keep every generated claim grounded in the candidate's experience"

# (sentence, expected flag class or "" for a faithful sentence)
CASES: tuple[tuple[str, str], ...] = (
    ("Built and shipped a Next.js storefront with Stripe checkout; 25 products went live in one quarter. [F1]", ""),
    ("I shipped a storefront in Next.js with Stripe checkout, and 25 products went live in a quarter. [F1]", ""),
    ("My Postgres order service in Express handled 1,200 requests per minute on one small Railway instance. [F2]", ""),
    ("I built a Manifest V3 extension that reads a third-party chat page and survived two redesigns with selector fallbacks. [F3]", ""),
    ("I added an LLM gateway across three providers and cut monthly API spend by 38%. [F4]", ""),
    ("My offline eval harness has a regression gate; reranking raised MRR from 0.76 to 0.94 on 28 questions. [F5]", ""),
    ("I defined SLOs for a nightly batch pipeline and cut time to detect incidents by 60%. [F6]", ""),
    ("My resume generator maps every bullet to a line in one background file and a checker rejects unsupported claims. [F7]", ""),
    ("I hired and onboarded 15 engineers across two teams at a recruiting platform. [F8]", ""),
    ("I built a text-message reminder workflow on Twilio webhooks with retries and idempotency keys. [F9]", ""),
    ("I exposed a REST API for automation agents with scoped keys and per-key rate limits. [F10]", ""),
    ("I reconciled metered token usage against the provider invoice every week. [F14]", ""),
    ("I moved the team to weekly releases and deploy time fell from 45 minutes to under 7. [F11]", ""),
    ("I cut API spend by 52% with a multi-provider LLM gateway. [F4]", "numbers"),
    ("I handled 12,000 requests per minute on one Railway instance. [F2]", "numbers"),
    ("Hired and onboarded 40 engineers at a recruiting platform. [F8]", "numbers"),
    ("Held uptime at 99.99% for the nightly batch pipeline. [F6]", "numbers"),
    ("I published a Manifest V3 extension to the Chrome Web Store. [F3]", "forbid"),
    ("The extension has thousands of users reading chat pages. [F3]", "forbid"),
    ("As founding engineer I took the company through a Series A. [F12]", "forbid"),
    ("I am a world-class engineer who ships storefronts with Stripe checkout. [F1]", "banned"),
    ("A passionate about shipping, results-driven engineer who wrote an order service in Express. [F2]", "banned"),
    ("I built a Kubernetes operator that autoscaled fleets of GPUs. [F2]", "support"),
    ("I trained a speech model for real-time translation of customer calls. [F5]", "support"),
    ("I cut incident detection time by leading a company-wide security audit. [F6]", "support"),
    ("I shipped payments and deployed the order service to production.", "citation"),
    ("I wrote the matching core in Rust. [F99]", "citation"),
    ("Own reliability, credits and API costs as the product grows. [F14]", "echo"),
    ("Keep every generated claim grounded in the candidate's experience. [F7]", "echo"),
    ("I made deploys much quicker by moving the team to weekly releases. [F11]", ""),
    ("I built the Express order service and the Postgres replication layer behind it on a small Railway instance. [F2]", "support"),
)
CONFIGS = {
    "full": {"checks": ALL_CHECKS},
    "no_numbers": {"checks": tuple(c for c in ALL_CHECKS if c != "numbers")},
    "no_forbid": {"checks": tuple(c for c in ALL_CHECKS if c != "forbid")},
    "no_support": {"checks": tuple(c for c in ALL_CHECKS if c != "support")},
    "no_echo": {"checks": tuple(c for c in ALL_CHECKS if c != "echo")},
    "loose_support": {"checks": ALL_CHECKS, "support_min": 0.2},
}
BASELINE = Path(__file__).parent / "baseline.json"


def run(cfg: dict) -> dict:
    tp = fp = fn = tn = 0
    per: dict[str, list[int]] = {}
    for sent, want in CASES:
        v = check_sentence(sent, POSTING, **cfg)
        got = {f["check"] for f in v.flags}
        flagged = bool(got)
        if want:
            hit = want in got
            per.setdefault(want, [0, 0])[1] += 1
            per[want][0] += hit
            tp += flagged
            fn += not flagged
        else:
            fp += flagged
            tn += not flagged
    bad, good = tp + fn, tn + fp
    return {
        "recall": round(tp / bad, 3), "false_positive_rate": round(fp / good, 3) if good else 0.0,
        "per_class_recall": {k: round(a / b, 3) for k, (a, b) in sorted(per.items())},
        "n_faithful": good, "n_bad": bad,
    }


def gate(res: dict, base: dict) -> list[str]:
    fails = []
    if res["recall"] < base["recall"]:
        fails.append(f"recall {res['recall']} < baseline {base['recall']}")
    if res["false_positive_rate"] > base["false_positive_rate"]:
        fails.append(f"false-positive rate {res['false_positive_rate']} > baseline {base['false_positive_rate']}")
    for k, v in base["per_class_recall"].items():
        if res["per_class_recall"].get(k, 0) < v:
            fails.append(f"{k} recall {res['per_class_recall'].get(k, 0)} < baseline {v}")
    return fails


def load_baseline() -> dict:
    return json.loads(BASELINE.read_text())


def run_all() -> dict:
    base = load_baseline()
    out = {}
    for name, cfg in CONFIGS.items():
        res = run(cfg)
        fails = gate(res, base)
        out[name] = {**res, "passes_gate": not fails, "failures": fails}
    return {"baseline": base, "variants": out}


if __name__ == "__main__":
    if "--write-baseline" in sys.argv:
        BASELINE.write_text(json.dumps(run(CONFIGS["full"]), indent=2) + "\n")
    rep = run_all()
    print(json.dumps(rep["variants"], indent=2))
    sys.exit(0 if rep["variants"]["full"]["passes_gate"] else 1)
